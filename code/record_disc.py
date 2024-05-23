import time,os
import numpy as np
import librosa as lbr
from threading import Thread
import subprocess

import pyaudio
import pyloudnorm

# idea: minimum time to loop -> if a song in playlist is shorter than this loop and only skip after min. time has been reached
# idea: use pyloudnorm

playback_sampling_rate=44100 # 44.1kHz
playback_chunk_size=5*1024

reload_on_pause_time=5 # reload if paused less than this number of seconds before the song ends

## Adaptive Volume Control
adaptive_volume_factor=0.95 # how quickly the adaptive volume filter adapts. Set to 1 to disable adaptive volume
target_loudness=50-24 # guideline for how loud a signal should be (-24 based on pyloudnorm paper, but scaling requires positive values)
max_adaptive=(0.5,10) # calibrated values, maximum effect the adaptive volume control can have

def bezier(x):
    #return 6*x**5 -15*x**4 + 10*x**3   # 5th degree polynomial spline
    return (np.exp(x)-1)/(np.exp(1)-1) # exponential
    #return x * x * (3.0 - 2.0 * x)     # cubic bezier


class Song:
    def __init__(self, song_file, has_lp=False, blocking_load=False):
        self.song_file=song_file
        self.has_lp=has_lp

        self.stream=None
        self.lp_stream=None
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
        self.moving_avg_loudness=target_loudness

        def load_task(obj):
            obj.rate=lbr.get_samplerate(obj.song_file)
            obj.duration=lbr.get_duration(path=obj.song_file)
            obj.rate_ratio=obj.rate/playback_sampling_rate
            obj.local_chunk_size=int(playback_chunk_size*obj.rate_ratio)
            obj.loudness_meter=pyloudnorm.Meter(obj.rate,block_size=obj.local_chunk_size/obj.rate)

            obj.stream = lbr.stream(obj.song_file,
                         block_length=1,
                         frame_length=obj.local_chunk_size,
                         hop_length=obj.local_chunk_size,
                         mono=True)
            if obj.has_lp:
                lp_path="../music/_fx/"+"_".join(obj.song_file.split("/")[2:])
                if not os.path.isfile(lp_path):
                    p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(obj.song_file,lp_path),shell=True)
                    print("Generating FX-Version...")
                    p.wait()
                    print("FX-Version generated!")
                obj.lp_stream = lbr.stream(lp_path,
                             block_length=1,
                             frame_length=obj.local_chunk_size,
                             hop_length=obj.local_chunk_size,
                             mono=True)

        thr = Thread(target=load_task,args=(self,))
        thr.start()
        if blocking:
            thr.join()

    def unload(self,fadeout_time=2,blocking=False):
        if self.stream is None:
            return

        def unload_task(obj,fadeout_time):
            while obj.volume>0.0:
                obj.volume_force=-1/fadeout_time
                time.sleep(0.1)

            obj.stream=None
            obj.lp_stream=None
            obj.info=None

        thr = Thread(target=unload_task,args=(self,fadeout_time))
        thr.start()
        if blocking:
            thr.join()

    def play(self,fade_time=2):
        if not self.stream is None:
            self.volume_force=1/fade_time
    def pause(self,fade_time=2):
        if not self.stream is None:
            self.volume_force=-1/fade_time

    def activate_lp(self,fade_time=2):
        if self.lp_stream is not None:
            self.lp_blend_force=1/fade_time
        else:
            self.lp_blend=1.0
    def deactivate_lp(self,fade_time=2):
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
            return np.zeros((chunk_size),dtype=np.float32)

        try:
            next_main=next(self.stream)
            if self.has_lp:
                next_lp=next(self.lp_stream)
        except StopIteration:
            # reload automatically if the iterator stops returning
            self.load()
            return np.zeros((chunk_size),dtype=np.float32)  

        # pad if returned chunks dont have enough samples (end of iterator)
        if len(next_main)!=self.local_chunk_size:
            next_main=np.pad(next_main,(0,self.local_chunk_size-len(next_main)))
        if self.has_lp and len(next_lp)!=self.local_chunk_size:
            next_lp=np.pad(next_main,(0,self.local_chunk_size-len(next_lp)))

        if self.has_lp:
            ret=(1-bezier(self.lp_blend))*next_main+bezier(self.lp_blend)*next_lp
        else:
            ret=next_main
        
        self.needle+=self.local_chunk_size
        
        
        loudness=50+self.loudness_meter.integrated_loudness(ret)
        # only update moving average if loudness is not too low (potentially caused by silences in the audio)
        if loudness>0.0:
            self.moving_avg_loudness=adaptive_volume_factor*self.moving_avg_loudness+(1-adaptive_volume_factor)*loudness
        ada_vol_corr=min(max_adaptive[1],max(max_adaptive[0],target_loudness/self.moving_avg_loudness))

        ret=self.volume*ada_vol_corr*ret

        if self.local_chunk_size!=playback_chunk_size:
            return np.interp(np.linspace(0,1,playback_chunk_size),np.linspace(0,1,self.local_chunk_size),ret)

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
    def __init__(self, songs, fade_times):
        self.songs=songs
        self.volume=1.0
        self.fade_time_volume,self.fade_time_lp,self.fade_time_crossfade=fade_times
        
        self.current_song=0
        self.n_songs=len(songs)

        if self.n_songs==1:
            self.n_songs+=1
            self.songs.append(Song(songs[0].song_file,songs[0].has_lp))

    def unload(self):
        for song in self.songs:
            song.unload(self.fade_time_volume)

    def get_next_chunk(self,chunk_size):
        #for song in self.songs:
        #    print(round(time.time()-strt,2),round(song.volume,2),round(song.lp_blend,2))
        #print("")
        current_song=self.songs[self.current_song]
        data=np.sum([song.get_next_chunk(chunk_size) for song in self.songs],axis=0)
        if current_song.remaining_playtime()<(self.fade_time_crossfade):
            self.skip_forward()

        return (self.volume*data)

    def skip_forward(self):
        # pause current song
        self.songs[self.current_song].pause(fade_time=self.fade_time_crossfade)
        self.current_song=(self.current_song+1)%len(self.songs)
        self.songs[self.current_song].play(fade_time=self.fade_time_crossfade)

        return

    def skip_backward(self):
        return

    def play(self):
        self.songs[self.current_song].play(self.fade_time_volume)
    def pause(self):
        self.songs[self.current_song].pause(self.fade_time_volume)
    def activate_lp(self):
        for song in self.songs:
            song.activate_lp(self.fade_time_lp)
        return
    def deactivate_lp(self):
        for song in self.songs:
            song.deactivate_lp(self.fade_time_lp)
        return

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
        if lp_active:
            self.deactivate_lp()
        else:
            self.activate_lp()


class Record_Player:
    ampl_corr=2**15

    def callback(self,in_data, chunk_size, time_info, status):
        if len(self.sounds)==0:
            data = np.zeros((chunk_size),dtype=np.int16)
        else:
            data = (self.master_vol*self.ampl_corr*np.sum([sound.get_next_chunk(chunk_size) for sound in self.sounds],axis=0)).astype(np.int16)
        return (data.tobytes(), pyaudio.paContinue)

    def __init__(self):
        self.master_vol=1.0
        self.sounds=[]

        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(format=self.p.get_format_from_width(2),
                        channels=1, 
                        rate=playback_sampling_rate,
                        output=True,
                        stream_callback=self.callback,
                        frames_per_buffer=playback_chunk_size)
        self.stream.start_stream()

    def close(self):
        self.stream.stop_stream()
        self.stream.close()
        self.p.terminate()

    def add(self,sound):
        self.sounds.append(sound)

    def remove(self,sound):
        #try:
        sound.unload()
        #self.sounds.remove(sound)
        #except Exception as e:
        #    print(e)
        #    print("Attempted to remove unregistered sound!")

    def __enter__(self):
        return self
    def __exit__(self,type,value,b):
        self.close()



def interpret_state(obj):
    if type(obj) is Record_Disc:
        sound=obj.songs[obj.current_song]
    else:
        sound=obj

    if sound.stream is None:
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
    if sound.lp_stream is None:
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


if __name__=="__main__":

    # play/pause, fx, crossfade
    fade_times_default=(2,2,5)

    with Record_Player() as P:  
        P.sounds.append(Record_Disc([Song("../music/diegetic/other/Two Hornpipes (Music).mp3"),
                                    Song("../music/non-diegetic/Adventurous/Adventure Awaits.mp3"),
                                    Song("../music/non-diegetic/Combat/Witcher 3 Megamix.mp3")],fade_times_default))
        # playlist/reloading test
        #P.sounds.append(Record_Disc([Song("../music/short1.mp3"),
        #                            Song("../music/short2.mp3")],fade_times_default))
        time.sleep(3)
        P.sounds[0].play()
        while True:  
            time.sleep(6)
            #SM.sounds[0].toggle_lp() 
            #time.sleep(6)
            #SM.sounds[0].skip_forward()

