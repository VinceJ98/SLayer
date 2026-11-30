import time,os,sys
import numpy as np
import librosa as lbr
import threading as thr
import multiprocessing as mp
import subprocess,shutil
import pathlib as pl

import pyaudio
import pyloudnorm

################################################

## Adaptive Volume Control - AdaVol (Comparatively CPU heavy!)
adaptive_volume_speed=0.1  # How quickly the adaptive volume filter adapts (0.0 disabled, 1.0 instantaneous correction, 0.05 recommended)
                           # WARNING: Setting this to zero will overwrite any commands given by the UI for activating/deactivating the feature
max_adaptive=(0.5,10)      # calibrated values, maximum effect the adaptive volume control can have

## Atmospheric Wavering for Reducing Monotony and Repetition
# Disabled by default, set wavering_amplitude != 0.0 when initializing a Record_Disc to use!
wavering_cycle_length_interval=(60,120) # the range of how long one wavering cycle should take in s
                                   # (will be sampled randomly for each record disc)

################################################

def bezier(x):
    #return 6*x**5 -15*x**4 + 10*x**3   # 5th degree polynomial spline
    return (np.exp(x)-1)/(np.exp(1)-1) # exponential
    #return x * x * (3.0 - 2.0 * x)     # cubic bezier

## General Playback Parameters
playback_sampling_rate=48000 # 44.1kHz is the default value for modern audio (only change this if you know what you are doing)
playback_chunk_size=5*1024   # sets how finely volume and effects fading can be resolved
                             # (5*1024 at standard rate means volume and effect fadings are updated about every 0.1s)

class Buffered_Stream:
    def __init__(self, song_path, block_length: int, frame_length, hop_length):
        self.block_length=block_length
        self.frame_length=frame_length
        self.is_mono=False

        self.stream=lbr.stream(str(song_path),
                         block_length=block_length,
                         frame_length=frame_length,
                         hop_length=frame_length,
                         mono=False,
                         fill_value=0.0)

        #self.filter=scipy.signal.butter(2, 500, 'low', fs=44100, output='sos')
        #self.buffer=scipy.signal.sosfilt(self.filter, self.buffer)

        self.buffer_it=0
        self.buffer=next(self.stream)
        if len(self.buffer.shape)==1:
            self.is_mono=True
            self.buffer=np.repeat(self.buffer[None,:],2,axis=0)
        self.load_next()

    def load_next(self):
        self.next_buffer=next(self.stream, None)
        if self.is_mono and self.next_buffer is not None:
            self.next_buffer=np.repeat(self.next_buffer[None,:],2,axis=0)

    def close(self):
        self.stream.close()

    def __iter__(self):
        return self

    def __next__(self):
        if self.buffer is None:
            raise StopIteration
        ret=self.buffer[:,self.frame_length*self.buffer_it:self.frame_length*(self.buffer_it+1)]
        self.buffer_it+=1
        if self.buffer_it>=self.block_length:
            self.buffer_it=0
            self.buffer=self.next_buffer
            thr.Thread(target=self.load_next,daemon=True).start()
        return ret.T # switch so channel-dim is last


reload_on_pause_time=5 # reload if paused less than this number of seconds before the song ends
class Song:
    def __init__(self, song_path, has_lp=False, blocking_load=False, lp_dir=pl.Path("./_fx")):
        if not type(song_path) is pl.PosixPath:
            song_path=pl.Path(song_path)
        self.song_path=song_path
        self.has_lp=has_lp
        self.has_adavol=None # set according to the state of the Record_Player when the song is added

        self.stream=None
        self.lp_stream=None
        self.lp_dir=lp_dir
        self.rate=None

        self.lp_blend=0.0
        self.lp_blend_force=0.0

        self.load(blocking_load)

    def load(self,blocking=False):
        # erase previous stream in case it existed
        self.stream=None
        self.lp_stream=None
        self.needle=0
        self.volume=0.0
        self.volume_force=0.0
        self.moving_avg_loudness=-24+50 # start at target loudness (-24 based on pyloudnorm paper, but
                                    # scaling requires positive values so shift by minimum loudness of -70)

        def load_task(obj):
            obj.rate=lbr.get_samplerate(path=str(obj.song_path))
            obj.duration=lbr.get_duration(path=str(obj.song_path))
            obj.rate_ratio=obj.rate/playback_sampling_rate
            obj.local_chunk_size=int(playback_chunk_size*obj.rate_ratio)
            obj.loudness_meter=pyloudnorm.Meter(obj.rate,block_size=obj.local_chunk_size/obj.rate)
            obj.stream = Buffered_Stream(obj.song_path,
                         block_length=10,
                         frame_length=obj.local_chunk_size,
                         hop_length=obj.local_chunk_size)
            if obj.has_lp:
                try:
                    if not os.path.exists(obj.lp_dir):
                        os.mkdir(obj.lp_dir)
                    lp_path=obj.lp_dir / obj.song_path.name
                    # create low-pass file if it doesnt exist or doesnt match the current song (based on duration)
                    if not os.path.isfile(lp_path) or lbr.get_duration(path=str(lp_path))!=obj.duration: 
                        create_lowpass_file(obj.song_path,lp_path)
                        """
                        p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(obj.song_path,lp_path),shell=True)
                        print("Generating FX-Version...")
                        p.wait()
                        print("FX-Version generated!")
                        """
                    obj.lp_stream = Buffered_Stream(lp_path,
                                 block_length=10,
                                 frame_length=obj.local_chunk_size,
                                 hop_length=obj.local_chunk_size)
                # catch and don't raise exception here since we allow songs without lp-effect
                except Exception as e:
                    print("Something went wrong while creating a low-pass variant of {}. Low-pass effect for this song will be unavailable.\n(Error message: {})".format(obj.song_path,e))
                    self.has_lp=False

        # check we can read valid data from the file
        try:
            lbr.get_duration(path=str(self.song_path))
        except Exception as e:
            print("Failed to read basic data from {} - File may be corrupted or unreadable.)".format(self.song_path))
            raise e

        loading_thread = thr.Thread(target=load_task,args=(self,))
        loading_thread.start()
        if blocking:
            loading_thread.join()

    def unload(self,fadeout_time=2,blocking=False, callback=lambda: None):
        if self.stream is None:
            return

        def unload_task(obj,fadeout_time,callback):
            while obj.volume>0.0:
                obj.volume_force=-1/fadeout_time
                time.sleep(0.1)

            obj.stream.close()
            obj.stream=None
            if obj.lp_stream is not None:
                obj.lp_stream.close()
                obj.lp_stream=None
            obj.info=None

            callback()

        unloading_thread = thr.Thread(target=unload_task,args=(self,fadeout_time,callback))
        unloading_thread.start()
        if blocking:
            unloading_thread.join()

    def play(self,fade_time=2):
        if not self.stream is None:
            self.volume_force=1/fade_time
    def pause(self,fade_time=2):
        if not self.stream is None:
            self.volume_force=-1/fade_time

    def set_lp(self, val : bool, fade_time=2):
        if val==True:
            if self.lp_stream is not None:
                self.lp_blend_force=1/fade_time
            else:
                self.lp_blend=1.0
        else:
            if self.lp_stream is not None:
                self.lp_blend_force=-1/fade_time
            else:
                self.lp_blend=0.0

    def remaining_playtime(self):
        if self.stream is None:
            return np.inf
        return self.duration-(self.needle/self.rate)

    def get_next_chunk(self,chunk_size):
        if self.stream is not None and (not self.has_lp or self.lp_stream is not None):
            self.update_effects(chunk_size/playback_sampling_rate)
        if self.stream is None or (self.has_lp and self.lp_stream is None) or self.volume==0.0:
            return np.zeros((chunk_size,2),dtype=np.float32)

        try:
            next_main=next(self.stream)
            if self.has_lp:
                next_lp=next(self.lp_stream)
        except StopIteration:
            # reload automatically if the iterator stops returning
            self.load()
            return np.zeros((chunk_size,2),dtype=np.float32)  

        # pad if returned chunks dont have enough samples (end of iterator)
        if len(next_main)!=self.local_chunk_size:
            next_main=np.pad(next_main,((0,self.local_chunk_size-len(next_main)),(0,0)))
        if self.has_lp and len(next_lp)!=self.local_chunk_size:
            next_lp=np.pad(next_lp,((0,self.local_chunk_size-len(next_lp)),(0,0)))

        if self.has_lp:
            ret=(1-bezier(self.lp_blend))*next_main+bezier(self.lp_blend)*next_lp
        else:
            ret=next_main
        
        self.needle+=self.local_chunk_size

        if self.has_adavol and adaptive_volume_speed!=0.0:
            loudness=self.loudness_meter.integrated_loudness(ret)+50 # shift to positive definite
            # only update moving average if loudness is not too low (caused by silences in the audio)
            if loudness>(-50+50):
                self.moving_avg_loudness=adaptive_volume_speed*loudness+(1-adaptive_volume_speed)*self.moving_avg_loudness
            ada_vol_corr=min(max_adaptive[1],max(max_adaptive[0],(-24+50)/self.moving_avg_loudness))
        else:
            ada_vol_corr=1.0

        ret=bezier(self.volume)*ada_vol_corr*ret

        if self.local_chunk_size!=playback_chunk_size:
            ret = np.stack([np.interp(np.linspace(0,1,playback_chunk_size),np.linspace(0,1,self.local_chunk_size),ret[:,ch]) for ch in range(ret.shape[1])],axis=-1)
        return ret

    def update_effects(self,time_step):
        if self.stream is not None and (not self.has_lp or self.lp_stream is not None):
            # apply force to vol_main
            self.volume+=self.volume_force*time_step
            if self.volume<0.0:
                self.volume=0.0
                self.volume_force=0.0

                # reload the song automatically if we pause close to the end
                if self.remaining_playtime()<reload_on_pause_time:
                    self.load()
            if self.volume>1.0:
                self.volume=1.0
                self.volume_force=0.0

            # apply force to vol_lp
            self.lp_blend+=self.lp_blend_force*time_step
            if self.lp_blend<0.0:
                self.lp_blend=0.0
                self.lp_blend_force=0.0
            if self.lp_blend>1.0:
                self.lp_blend=1.0
                self.lp_blend_force=0.0

class Record_Disc:
    def __init__(self, songs, fade_times=(2,2,5), songchange_callback=lambda new_song: None, wavering_amplitude=0.0):
        if len(songs)==0:
            raise Exception("Record-Disc requires at least one Song.")
        self.songs=songs
        self.volume=1.0
        self.fade_time_volume,self.fade_time_lp,self.fade_time_crossfade=fade_times
        
        self.current_song=0
        self.n_songs=len(songs)

        # how much wavering should affect a track (0.0 disabled, 1.0 periodically fade to silence,
        # about 0.3 for slight, 0.5 for moderate and 0.8 for strong variations)
        self.wavering_amplitude=wavering_amplitude
        self.wavering_cycle_length=np.random.uniform(wavering_cycle_length_interval[0],wavering_cycle_length_interval[1])

        self.wavering_phase=0.0

        if self.n_songs==1:
            self.n_songs+=1
            self.songs.append(Song(songs[0].song_path,songs[0].has_lp,lp_dir=songs[0].lp_dir))

        self.songchange_callback=songchange_callback
        self.songchange_callback(self.songs[self.current_song]) # communicate first song

    @property
    def has_lp(self):
        return all([s.has_lp for s in self.songs])

    def unload(self,callback=lambda: None):
        for i,song in enumerate(self.songs):
            # only execute callback on the currently playing song
            song.unload(self.fade_time_volume,callback=callback if i==self.current_song else lambda: None)

    def get_next_chunk(self,chunk_size):
        #for song in self.songs:
        #    print(round(time.time()-strt,2),round(song.volume,2),round(song.lp_blend,2))
        #print("")
        current_song=self.songs[self.current_song]
        data=np.sum(np.stack([song.get_next_chunk(chunk_size) for song in self.songs]),axis=0)
        
        if current_song.remaining_playtime()<min(self.fade_time_crossfade,current_song.duration//2): # adaptive crossfade for very short songs
            self.skip_forward()

        #wavering_vol=(1-self.wavering_amplitude*np.abs(np.sin(0.5*self.wavering_phase)))  # spiky
        wavering_vol=1-self.wavering_amplitude*0.5*(1-np.cos(self.wavering_phase))         # wavy

        #if self.wavering_amplitude>0.0: # don't advance unless we are including wavering to avoid hard volume changes on toggle
        self.wavering_phase+=2*np.pi*(chunk_size/playback_sampling_rate)/self.wavering_cycle_length
        return (self.volume*bezier(wavering_vol)*data)

    def _switch_current(self, next_song):
        if interpret_state(self.songs[self.current_song])["main"]=="playing":
            self.songs[self.current_song].pause(fade_time=min(self.fade_time_crossfade,self.songs[self.current_song].duration//2))  # adaptive crossfade for very short songs
            self.songs[next_song].play(fade_time=min(self.fade_time_crossfade,self.songs[self.current_song].duration//2))           # adaptive crossfade for very short songs

        self.current_song=next_song
        self.songchange_callback(self.songs[self.current_song])

    def skip_forward(self):
        self._switch_current((self.current_song+1)%len(self.songs))
        return

    def skip_backward(self):        
        self._switch_current((self.current_song-1)%len(self.songs))
        return

    def get_playing_title(self):
        return self.songs[self.current_song].song_path.stem

    def play(self):
        self.songs[self.current_song].play(self.fade_time_volume)
    def pause(self):
        self.songs[self.current_song].pause(self.fade_time_volume)
    def set_lp(self,val : bool):
        for song in self.songs:
            song.set_lp(val,self.fade_time_lp)
    def set_adavol(self,val : bool):
        for song in self.songs:
            song.has_adavol=val

    def toggle(self):
        if interpret_state(self.songs[self.current_song])["main"]=="playing":
            self.pause()
        else:
            self.play()

    def toggle_lp(self):
        lp_active=False
        for song in self.songs:
            if interpret_state(song)["lp"] in ("active" or "activating"):
                lp_active=True
                break
        self.set_lp(not lp_active)

def _stream_worker(q, stop, device_idx):
    """The actual audio engine."""
    p = pyaudio.PyAudio()

    avail_idx= [i for i in range(p.get_host_api_info_by_index(0).get("deviceCount")) \
                  if p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0]
    if not device_idx in avail_idx:
        device_idx = None

    def audio_callback(in_data, chunk_size, time_info, status):
        if not q.empty():
            return (q.get(), pyaudio.paContinue)
        else:
            return (np.zeros((chunk_size,2),dtype=np.float32), pyaudio.paContinue)

    stream = p.open(format=pyaudio.paFloat32,
                    channels=2, 
                    rate=playback_sampling_rate,
                    output=True,
                    stream_callback=audio_callback,
                    frames_per_buffer=playback_chunk_size,
                    output_device_index=device_idx)
    stream.start_stream()
    while not stop.is_set():
        time.sleep(0.1)    
    stream.stop_stream()
    stream.close()
    p.terminate()

def _get_devices_worker(devices_dict):
    p = pyaudio.PyAudio()
    devices_dict.update({p.get_device_info_by_host_api_device_index(0, i).get('name'):i \
                        for i in range(p.get_host_api_info_by_index(0).get("deviceCount")) \
                        if p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0})
    

class Record_Player:
    def __init__(self, has_adavol=True):
        self.master_vol=1.0
        self.has_adavol=has_adavol
        self.sounds=[]

        self.data_queue = mp.Queue()
        self.kill_stream_flag = mp.Event()

        self.kill_feeder_flag = thr.Event()
        self.feeder_thread = thr.Thread(target=self._feeder_thread, daemon=True)
        self.feeder_thread.start()

        #self.stop_monitor = False
        #self.device_monitor_thread = thr.Thread(target=self._device_switch_monitor_thread, daemon=True)
        #self.device_monitor_thread.start()

        self._launch_audiostream()

    def destroy(self):
        self.kill_stream_flag.set()
        self.kill_feeder_flag.set()
        #self.stop_monitor = True

    def add(self,sound):
        # make sure global effects on added sounds are set accordingly to the players settings
        sound.set_adavol(self.has_adavol)
        #sound.wavering_amplitude=self.wavering_amplitude
        self.sounds.append(sound)

    # improve this!
    def remove(self,sound):
        #try:
        sound.unload(callback=lambda: self.sounds.remove(sound))
        #self.sounds.remove(sound)
        #except Exception as e:
        #    print(e)
        #    print("Attempted to remove unregistered sound!")

    def set_adavol(self,val : bool):
        self.has_adavol=val
        for sound in self.sounds:
            sound.set_adavol(val)

    def reinint_stream(self,audio_device_idx=None):
        if audio_device_idx==self.current_audio_device_idx:
            pass
        self.kill_stream_flag.set() 
        if self.stream_process:
            self.stream_process.terminate() # is this necessary or even bad?
            self.stream_process.join()
        self._launch_audiostream(audio_device_idx)

    def get_available_devices(self):
        devices_dict = mp.Manager().dict()
        proc = mp.Process(target=_get_devices_worker, args=(devices_dict,))
        proc.start()
        proc.join()
        return devices_dict

    #def set_wavering_amplitude(self,val : float):
    #    self.wavering_amplitude = val
    #    for sound in self.sounds:
    #        sound.wavering_amplitude = val

    def _launch_audiostream(self,audio_device_idx=None):
        """Starts the heavy-lifting playback process."""
        self.kill_stream_flag.clear()
        self.current_audio_device_idx=audio_device_idx
        self.stream_process = mp.Process(
            target=_stream_worker, 
            args=(self.data_queue, self.kill_stream_flag, audio_device_idx), 
            daemon=True
        )
        self.stream_process.start()
        

    def _get_next_audio_chunk(self):
        if len(self.sounds)==0:
            data = np.zeros((playback_chunk_size,2),dtype=np.float32)
        else:
            data = bezier(self.master_vol)*np.sum([sound.get_next_chunk(playback_chunk_size) for sound in self.sounds],axis=0)
        data=np.clip(data,-1,1)
        data=data.astype(np.float32,copy=False).flatten().tobytes() # convert to required pyaudio format 
        return data

    def _feeder_thread(self):
        while not self.kill_feeder_flag.is_set():
            if self.data_queue.empty():
                self.data_queue.put(self._get_next_audio_chunk())
            else:
                time.sleep(0.33*playback_chunk_size/playback_sampling_rate)

    def _device_switch_monitor_thread(self):
        self.streaming_device=get_current_sound_device()    
        while not self.stop_monitor:
            current_device = get_current_sound_device()
            if current_device!=self.streaming_device:
                self.streaming_device=current_device
                self.reinint_stream()
            time.sleep(1)


    def __enter__(self):
        return self
    def __exit__(self,type,value,b):
        self.destroy()



def interpret_state(obj):
    if type(obj) is Record_Disc:
        sound=obj.songs[obj.current_song]
    else:
        sound=obj

    if sound is None or sound.stream is None:
        main_state="unloaded"
    else:
        if sound.volume_force==0.0:
            if sound.volume==0.0:
                main_state="paused"
            else:
                main_state="playing"
        else:
            if sound.volume_force<0.0:
                main_state="pausing"
            else:
                main_state="playing"
    if sound is None or sound.lp_stream is None:
        lp_state="unloaded"
    else:
        if sound.lp_blend_force==0.0:
            if sound.lp_blend==0.0:
                lp_state="inactive"
            else:
                lp_state="active"
        else:
            if sound.lp_blend_force<0.0:
                lp_state="deactivating"
            else:
                lp_state="activating"

    return {"main":main_state,"lp":lp_state}

import soundfile as sf
from scipy.signal import butter, lfilter
def create_lowpass_file(input_path, output_path, cutoff=1000, order=2,):
    if os.path.exists(str(input_path)):
        audio_data, samplerate = sf.read(str(input_path))
        # apply butter-lowwpass filter
        nyquist_freq = 0.5 * samplerate
        normalized_cutoff = cutoff / nyquist_freq
        b_coeff, a_coeff = butter(order, normalized_cutoff,btype="lowpass", analog=False)

        if len(audio_data.shape) == 2 and audio_data.shape[1] == 2:
            left_channel = lfilter(b_coeff, a_coeff, audio_data[:, 0])
            right_channel = lfilter(b_coeff, a_coeff, audio_data[:, 1])
            filtered_data = np.column_stack((left_channel, right_channel))
        else:
            filtered_data = lfilter(b_coeff, a_coeff, audio_data)

        sf.write(str(output_path), filtered_data, samplerate)

def get_current_sound_device():
    os_type=sys.platform
    if os_type == "darwin": # macOS
        try:
            output = subprocess.check_output(["system_profiler", "SPAudioDataType"], encoding='utf-8')
            return "".join(output[:output.find("Default Output")].split("\n")[-4:]).strip()
        except:
            return None
            
    elif os_type.startswith("win"):
        try:
            # Simplified Windows probe
            output = subprocess.check_output(
                ["powershell", "-Command", "Get-CimInstance Win32_SoundDevice | Select-Object -ExpandProperty Name"], 
                encoding='utf-8'
            )
            return output.strip()
        except:
            return None

# quick test
if __name__=="__main__":
    #Buffered_Stream("../music/Music/Driving/Adventurous/Adventure Awaits.mp3",2,playback_chunk_size,playback_chunk_size)


    # play/pause, fx, crossfade
    fade_times=(2,2,5)

    with Record_Player() as P:  
        P.add(Record_Disc([
                                    Song("../music/Music/Driving/Adventurous/Adventure Awaits.mp3"),
                                    #Song("../music/Other/Two Hornpipes (Music).mp3"),
                                    #Song("../music/Combat/Witcher 3 Megamix.mp3")
                                    ],fade_times))

        time.sleep(1)
        P.sounds[0].play()
        time.sleep(5)
        #P.reinint_stream()
        while True:  
            time.sleep(6)
            #SM.sounds[0].toggle_lp() 
            time.sleep(6)
            #SM.sounds[0].skip_forward()

