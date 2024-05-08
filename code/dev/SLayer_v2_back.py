## TODO
# - Playlist Crossfade
# - Improved Playlist Player UI (jump forward and backward, song title display)
# - Scalable UI
# - yt-dlp dialogue for longer songs
# - Song Browser with Tagging Functionality
# - Windows safe port (UI look and command line functionalities!)

# -> C++ port (fmod, qt, qtquick/qml)

import pyaudio,pydub
import os,sys,random,time
import numpy as np
from threading import Thread
from multiprocessing import Process
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as fd
import subprocess

# music, ambient, effects
max_minutes_categories=(30,5,5)
# play/pause, fx, crossfade
fade_times_default=(2,2,5)

def bezier(x):
    return x * x * (3.0 - 2.0 * x)

def read_mp3(path, create_lp=True,max_minutes=10, rand_strt_pt=False, equalize=True, normalize=False):
    # passing strt_pt=-1 will generate a random starting point
    def _read_file(path,max_minutes,strt_pt=0):
        """MP3 to numpy array"""
        a_res = pydub.AudioSegment.from_mp3(path)

        # this is in ms!, only use for a
        max_pts=max_minutes*60*1000
        if len(a_res)>max_pts:
            if strt_pt==-1:
                strt_pt=np.random.randint(0,len(a_res)-max_pts)
            a_res=a_res[strt_pt:strt_pt+max_pts]

        y_res = np.array(a_res.get_array_of_samples())
        return a_res,y_res,strt_pt

    a,y,strt_pt=_read_file(path,max_minutes,-1 if rand_strt_pt else 0)
    if create_lp:
        lp_path="../music/_fx/"+"_".join(path.split("/")[2:])
        if not os.path.isfile(lp_path):
            p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(path,lp_path),shell=True)
            print("Generating FX-Version...")
            p.wait()
            print("FX-Version generated!")
        _,y_lp,_=_read_file(lp_path,max_minutes,strt_pt)
    else:
        y_lp = None
    if a.channels == 2:
        y = y.reshape((-1, 2))
        if create_lp:
            y_lp = y_lp.reshape((-1, 2))

    if equalize:
        y=(np.float32(y)*2500/(np.float32(y).std())).astype(np.int16)
        if create_lp:
            y_lp=(np.float32(y_lp)*2500/(np.float32(y).std())).astype(np.int16)

    if normalize:
        y=np.float32(y) / 2**15
        if create_lp:
            y_lp=np.float32(y_lp) / 2**15



    return y, y_lp,{"rate":a.frame_rate,"sample_width":a.sample_width,"channels":a.channels}



def get_mp3s_in_dir(path,nice_naming=False, return_subdirs=False):
    if not os.path.isdir(path):
        return []
    files=[]
    subdirs=[]
    for subdirpath,_,subdirfiles in os.walk(path):
        if not subdirpath==path:
            subdirs.append((subdirpath[len(path):] if nice_naming else subdirpath)+"/")
        for file in subdirfiles:
            if file.endswith(".mp3"):
                files.append(subdirpath+"/"+file)
                if nice_naming:
                    files[-1]=files[-1][len(path):-4]
                    if files[-1][0]=="/":
                        files[-1]=files[-1][1:]
    if return_subdirs:
        files+=subdirs
    return files

# shortens data by blending_pts
def crossfade_loop(data, blending_pts):
    # if we dont have enough points to blend within blending_pts, blend with all the existing points
    if 2*blending_pts>=len(data):
        blending_pts=int(len(data)/2)
    pt_weights=bezier(np.linspace(0,1,blending_pts))[:,None]
    # perform a crossfade
    data[-blending_pts:]=pt_weights[::-1]*data[-blending_pts:]+pt_weights*data[:blending_pts]
    # remove the first part that was just added at the end
    return data[blending_pts:]

class SoundMixer:
    def callback(self,in_data, frame_count, time_info, status):
        #data=sound.readframes(frame_count)
        data = self.get_next_audio_chunk(frame_count).tobytes()
        return (data, pyaudio.paContinue)

    def __init__(self,info,fade_times=fade_times_default):
        self.master_vol=1.0
        self.sounds={}
        self.info=info
        self.running_idx=0
        self.fade_time,self.fade_time_fx,self.crossfade_time=fade_times
        self.kill_idx=[]
        self.kill_confirmed=[]

        # instantiate PyAudio (1)
        self.p = pyaudio.PyAudio()
        # define callback (2)
        
        # open stream using callback (3)
        self.stream = self.p.open(format=self.p.get_format_from_width(info["sample_width"]),
                        channels=self.info["channels"], 
                        rate=self.info["rate"],
                        output=True,
                        stream_callback=self.callback,
                        frames_per_buffer=1024*5)
        # start the stream (4)
        self.stream.start_stream()
        
    def toggle_play(self,idx):
        if self.sounds[idx]["blend_vol"]>0.0:
            self.blend_values(idx,0.0,"blend_vol",self.fade_time)
        else:
            self.blend_values(idx,1.0,"blend_vol",self.fade_time)
    def toggle_lp(self,idx):
        # dont allow lp_toggle if there is no lp_data
        if type(self.sounds[idx]["data_lp"]) is np.ndarray:
            if self.sounds[idx]["lp_blend"]>0.5:
                self.blend_values(idx,0.0,"lp_blend",self.fade_time_fx)
            else:
                self.blend_values(idx,1.0,"lp_blend",self.fade_time_fx)
    def set_volume(self,idx,vol):
        self.sounds[idx]["vol"]=vol
    def set_loop(self,idx,loop):
        self.sounds[idx]["loop"]=loop
    # schedule sound for removal
    def remove_sound(self,idx):
        self.kill_idx.append(idx)
    
    def set_all_play(self,val):
        for idx,sound in self.sounds.items():
            self.blend_values(idx,1.0 if val else 0.0,"blend_vol",self.fade_time)          
    
    def set_all_fx(self,val):
        for idx,sound in self.sounds.items():
            self.blend_values(idx,1.0 if val else 0.0,"lp_blend",self.fade_time_fx)

    # passing a directory will load all mp3-files in it as a playlist
    # in this case loop is ignored!
    def load_path(self,path,create_lp=True,max_minutes=10,autoPlay=True,loop=True,blocking=False):
        # if path is a file
        if os.path.isfile(path):
            return self.load_file(path,create_lp,max_minutes,autoPlay,loop,blocking=blocking)
        # if path is a folder
        elif os.path.isdir(path):
            files=get_mp3s_in_dir(path)
            # random shuffling
            files=random.sample(files, len(files))
            # load the first file in memory and save the other paths for later
            idx=self.load_file(files[0],create_lp,max_minutes,autoPlay,loop=False,blocking=blocking)
            # rotate playlist by one
            files.append(files.pop(0))
            # we need to remember max_minutes for later file-loading
            self.sounds[idx].update({"playlist_files":files, "max_minutes":max_minutes,"playlist_switching":False})
            return idx
        else:
            raise Exception("Given path {} is neither a directory nor a file!".format(path))

    # loading a file while blend_vol>0 or vol>0 will pause the file first
    def load_file(self,path,create_lp=True,max_minutes=10,autoPlay=True,loop=True,write_idx=None,blocking=False):
        # are we adding a new sound or writing to an existing one?
        if write_idx!=None:
            idx=write_idx 
        else:
            idx=self.running_idx
            self.running_idx+=1
            self.sounds.update({idx:{"data":None,"data_lp":None,"vol":1.0,"blend_vol":0.0,"lp_blend":0,"needle":0,"info":None,"loop":loop,"blending_blend_vol":False,"blending_lp_blend":False}})

        def load_task(obj,idx,path,create_lp,max_minutes,autoPlay,loop):
            # do not load a new file while a thread is working on the data
            while obj.sounds[idx]["blending_blend_vol"]:
                time.sleep(0.1)
            # if a sound is still playing wait until a pause command is executed successfully
            # and erase the data only after its finished
            if obj.sounds[idx]["blend_vol"]>0.0:
                while not obj.blend_values(idx,0.0,"blend_vol",obj.fade_time):
                    time.sleep(0.1)
            # wait until the pausing command is finished
            while obj.sounds[idx]["blending_blend_vol"]:
                time.sleep(0.1)

            obj.sounds[idx]["data"]=None
            obj.sounds[idx]["data_lp"]=None
            obj.sounds[idx]["info"]=None

            data,data_lp,info=read_mp3(path,create_lp,max_minutes,True)
            print("Sound {} loaded!".format(path))

            # modify data to loop seamlessly if the sound is shorter 
            # than 3 times the crossfade time it will not be crossfaded in any case!
            if loop and len(data)>3*obj.crossfade_time*info["rate"]:
                data=crossfade_loop(data,obj.crossfade_time*info["rate"])
                if type(data_lp) is np.ndarray:
                    data_lp=crossfade_loop(data_lp,obj.crossfade_time*info["rate"])

            obj.sounds[idx]["data"]=data
            obj.sounds[idx]["data_lp"]=data_lp
            obj.sounds[idx]["info"]=info
            obj.sounds[idx]["needle"]=0
            obj.sounds[idx]["loop"]=loop


            if autoPlay:
                obj.toggle_play(idx)
            if "playlist_files" in obj.sounds[idx].keys():
                obj.sounds[idx]["playlist_switching"]=False

        thr = Thread(target=load_task,args=(self,idx,path,create_lp,max_minutes,autoPlay,loop))
        thr.start()
        if blocking:
            thr.join()
        return idx

    def get_next_audio_chunk(self,chunk_size):
        data=np.zeros((chunk_size,self.info["channels"])).astype(np.float32)
        for idx,sound in self.sounds.items():
            if type(sound["data"]) is np.ndarray:
                if sound["vol"]>0.0 and sound["blend_vol"]>0.0: 

                    # pause if
                    # - the sound has been scheduled to kill        
                    # - we are close to the end of the file and it does not loop (will reset to start automatically because its paused at the end)
                    if idx in self.kill_idx or not sound["loop"] and (len(sound["data"])-sound["needle"])<self.fade_time*self.info["rate"]:
                        self.blend_values(idx,0.0,"blend_vol",self.fade_time)
                    
                    # special handling if we are at the end of the data
                    if sound["needle"]+chunk_size>len(sound["data"]):
                        remaining_frames=len(sound["data"])-sound["needle"]
                        data[:remaining_frames]+=sound["vol"]*sound["blend_vol"]*((1-sound["lp_blend"])*sound["data"][sound["needle"]:]+ (sound["lp_blend"]*sound["data_lp"][sound["needle"]:] if type(sound["data_lp"]) is np.ndarray else 0.0))
                        # if we are looping stitch start and end together
                        if sound["loop"]:
                            overflow_frames=chunk_size-remaining_frames
                            data[remaining_frames:]+=sound["vol"]*sound["blend_vol"]*((1-sound["lp_blend"])*sound["data"][0:overflow_frames]+ (sound["lp_blend"]*sound["data_lp"][0:overflow_frames] if type(sound["data_lp"]) is np.ndarray else 0.0))
                            sound["needle"]=overflow_frames

                    else:
                        data+=sound["vol"]*sound["blend_vol"]*((1-sound["lp_blend"])*sound["data"][sound["needle"]:sound["needle"]+chunk_size]+(sound["lp_blend"]*sound["data_lp"][sound["needle"]:sound["needle"]+chunk_size] if type(sound["data_lp"]) is np.ndarray else 0.0))
                        sound["needle"]+=chunk_size
                # if the sound has been reset to the start (needle=1) after ending and part of a playlist, load the next sound
                elif "playlist_files" in sound.keys() and not sound["playlist_switching"] and sound["needle"]==1: 
                    sound["playlist_switching"]=True
                    self.load_file(sound["playlist_files"][0],not sound["data_lp"]==None,sound["max_minutes"],True,False,write_idx=idx)
                    # rotate playlist
                    sound["playlist_files"].append(sound["playlist_files"].pop(0))
                
                elif idx in self.kill_idx:
                    self.kill_confirmed.append(idx)
                    self.kill_idx.remove(idx)
        
        # remove all confirmed sounds scheduled for removal
        for idx in self.kill_confirmed:
            self.sounds.pop(idx)
        self.kill_confirmed=[]
         

        return (self.master_vol*data).astype(np.int16)

    # Will do nothing if the file is not yet loaded
    # return True if blending was successfully initialized and False if not
    def blend_values(self,idx,tVal,tKey,t):
        def blend_task(obj,idx,tVal,tKey,t):

            sound=obj.sounds[idx]
            sound["blending_"+tKey]=True
  
            val=sound[tKey]
            dVal=tVal-val
            # dont do anything if the target value is reached already
            if dVal==0:
                return
            fade_steps=int(t/0.1)

            for i in range(fade_steps+1):
                sound[tKey]=val+dVal*bezier(i/fade_steps)
                time.sleep(0.1)

            sound["blending_"+tKey]=False

            # if the track is paused near the end, reset the needle automatically to the start
            # to make resuming sound smooth (set to 1 because 0 is reserved as marker for newly loaded sound)
            if tKey=="blend_vol" and tVal==0.0 and (len(sound["data"])-sound["needle"])<obj.fade_time*obj.info["rate"]:
                sound["needle"]=1

        # dont apply changes if the data is not yet loaded
        if type(self.sounds[idx]["data"]) is np.ndarray and not self.sounds[idx]["blending_"+tKey]:
            thr = Thread(target=blend_task,args=(self,idx,tVal,tKey,t))
            thr.start()
            return True
        else:
            return False

    def close(self):
        # stop stream (6)
        self.stream.stop_stream()
        self.stream.close()
        # close PyAudio (7)
        self.p.terminate()

    def __enter__(self):
        return self
    def __exit__(self,type,value,b):
        self.close()

class SoundController:
    img_size=50
    padx=0
    combobox_width=20
    ## Play Button
    def Btoggle_play(self,event):
        if not self.busy and self.idx!=None and not self.mixer.sounds[self.idx]["blending_blend_vol"]:
            
            # we are pausing
            if self.mixer.sounds[self.idx]["blend_vol"]==0.0:
                self.play_button["image"]=self.pause_image
            else:
                self.play_button["image"]=self.play_image    
            self.mixer.toggle_play(self.idx)
            
    ## FX Button
    def Btoggle_fx(self,event):
        if not self.busy and self.idx!=None:
            if self.mixer.sounds[self.idx]["lp_blend"]<0.5:
                self.fx_button["image"]=self.fx_image
            else:
                self.fx_button["image"]=self.noFx_image
            self.mixer.toggle_lp(self.idx)

    def __init__(self, mixer, gui, parent_frame,pos,search_dir="../music/",allow_fx=True, max_minutes=10):
        self.parent_frame=parent_frame
        self.mixer=mixer
        self.gui=gui
        self.search_dir=search_dir
        self.allow_fx=allow_fx
        self.max_minutes=max_minutes

        self.file=None
        self.busy=False
        self.idx=None

        

        frame=ttk.Frame(parent_frame)
        frame.grid(row=pos[0],column=pos[1])
        parent_frame.rowconfigure(pos[0],weight=1)
        parent_frame.columnconfigure(pos[1],weight=1)
        self.frame=frame
        frame.rowconfigure(0,weight=1)
        frame.rowconfigure(1,weight=1)
        frame.columnconfigure(0,weight=1)
        frame.columnconfigure(1,weight=1)
        frame.columnconfigure(2,weight=1)
        frame.columnconfigure(3,weight=1)
        self.frame=frame

        self.selected_sound = tk.StringVar()
        self.sound_selector=ttk.Combobox(frame,width=self.combobox_width, values=get_mp3s_in_dir(self.search_dir,True,True),textvariable=self.selected_sound)
        self.sound_title=ttk.Label(frame,text="Placeholder",font=("Futura", 15))
        self.sound_selector.grid(column=0,row=0,columnspan=4,pady=10)
        
        def sound_selected(event):

            def thr_handle_selection(entry):
                self.busy=True
                # disable UI for loading
                self.slider["state"]="disabled"
                self.play_button["image"]=self.play_disabled_image
                self.fx_button["image"]=self.fx_disabled_image
                self.remove_button["image"]=self.remove_disabled_image
                self.sound_selector["state"]="disabled"

                try:
                    # listed entry: load from sound-file list
                    if entry in get_mp3s_in_dir(self.search_dir,True,True):
                        
                        file="{}{}".format(self.search_dir,entry)
                        title=entry
                        if not entry[-1]=="/":
                            file+=".mp3"
                        else:
                            file=file[:-1]
                    # custom entry: attempt to download from youtube
                    else: 
                        before_names=get_mp3s_in_dir(self.search_dir,True)
                        print("Downloading link {}...".format(entry))
                        p=subprocess.Popen("yt-dlp -o \"{}%(title)s.%(ext)s\" -x --audio-format \"mp3\" --no-playlist --restrict-filename \"{}\"".format(self.search_dir,entry),shell=True)                            
                        p.wait()

                        title=""
                        for sound in get_mp3s_in_dir(self.search_dir,True):
                            if not sound in before_names:
                                title=sound
                                break
                        print("Sound \"{}\" downloaded!".format(title))
                        self.gui.update_filelists()
                        file="{}{}.mp3".format(self.search_dir,title)


                    # if we already play this file dont change anything
                    if file==self.file:
                        self.busy=False 
                        return
                    self.file=file

                    self.idx=self.mixer.load_path(file,max_minutes=self.max_minutes,create_lp=self.allow_fx,autoPlay=False,blocking=True)

                    # change selection box to a cleaned up title-label
                    if title[-1]=="/":
                        nice_title=title.split("/")[-2].replace("_"," ")+"/"
                    else:
                        nice_title=title.split("/")[-1].replace("_"," ")
                    if len(nice_title)>20:
                        nice_title=nice_title[:20]+"..."
                    self.sound_title.configure(text=nice_title)
                    self.sound_title.grid(column=0,row=0,columnspan=4,pady=10)
                    self.sound_selector.grid_remove()

                except Exception as e:
                    print(e)
                    print("There was a problem loading {}. File was not loaded.".format(title))
                    self.busy=False 
                    self.file=None
                    self.idx=None
                    self.sound_selector["state"]="normal"
                    return

                # reset UI
                self.play_button["image"]=self.play_image
                self.fx_button["image"]=self.noFx_image
                self.remove_button["image"]=self.remove_image
                self.slider["state"]="normal"
                self.sound_selector["state"]="normal"

                self.busy=False 
                self.slider.set(0.5)

                return

            if not self.busy:
                entry=self.selected_sound.get()
                thr = Thread(target=thr_handle_selection,args=(entry,))
                thr.start()

        self.sound_selector.bind('<<ComboboxSelected>>', sound_selected)
        self.sound_selector.bind('<Return>', sound_selected)

        self.play_image =ImageTk.PhotoImage(Image.open("../images/play.png").resize((self.img_size,self.img_size)))
        self.pause_image=ImageTk.PhotoImage(Image.open("../images/pause.png").resize((self.img_size,self.img_size)))
        self.play_disabled_image =ImageTk.PhotoImage(Image.open("../images/play_grey.png").resize((self.img_size,self.img_size)))
        self.pause_disabled_image=ImageTk.PhotoImage(Image.open("../images/pause_grey.png").resize((self.img_size,self.img_size)))

        self.play_button=ttk.Label(frame, image=self.play_disabled_image)
        self.play_button.grid(column=0, row=1,padx=self.padx)
        self.play_button.bind("<Button-1>", self.Btoggle_play)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((self.img_size,self.img_size)))
        self.noFx_image=ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((self.img_size,self.img_size)))
        self.fx_disabled_image =ImageTk.PhotoImage(Image.open("../images/fx_grey.png").resize((self.img_size,self.img_size)))
        self.fx_button=ttk.Label(frame, image=self.fx_disabled_image)
        if self.allow_fx:
            self.fx_button.grid(column=1, row=1,padx=self.padx)
            self.fx_button.bind("<Button-1>", self.Btoggle_fx)

        ## Volume Slider
        def slider_changed(event):
            if not self.busy and self.idx!=None:
                self.mixer.set_volume(self.idx,float(event))

        self.slider = ttk.Scale(frame,from_=0,to=1,orient='horizontal',command=slider_changed)
        self.slider.grid(column=2,row=1,padx=self.padx)
        self.slider.set(0.5)
        self.slider["state"]="disabled"
        
        ## Remove Button
        def remove_slot(event):
            if not self.busy and self.idx!= None:
                # remove song
                self.mixer.remove_sound(self.idx)
                
                self.file=None
                self.idx=None
                # reset UI
                self.play_button["image"]=self.play_disabled_image
                self.fx_button["image"]=self.fx_disabled_image
                self.remove_button["image"]=self.remove_disabled_image
                self.slider.set(0.5)
                self.slider["state"]="disabled"

                # change title-label to selection box
                self.sound_title.grid_remove()
                self.sound_selector.grid(column=0,row=0,columnspan=4,pady=10)
                self.sound_selector["state"]="normal"
                
        self.remove_image =ImageTk.PhotoImage(Image.open("../images/quit.png").resize((self.img_size,self.img_size)))
        self.remove_disabled_image =ImageTk.PhotoImage(Image.open("../images/quit_grey.png").resize((self.img_size,self.img_size)))
        self.remove_button=ttk.Label(frame, image=self.remove_disabled_image)
        self.remove_button.grid(column=3, row=1,padx=self.padx)
        self.remove_button.bind("<Button-1>", remove_slot)

class MasterController:
    img_size=50
    padx=0
    combobox_width=20
    ## Play Button
    def Bpause_play(self,event):
        for slot in self.GUI.players:
            if slot.idx!=None and slot.mixer.sounds[slot.idx]["blend_vol"]>0.0:
                slot.Btoggle_play(None)
            
    ## FX Button
    def Bdisable_fx(self,event):
        for slot in self.GUI.players:
            if slot.idx!=None and slot.mixer.sounds[slot.idx]["lp_blend"]>=0.5:
                slot.Btoggle_fx(None)
    def Benable_fx(self,event):
        for slot in self.GUI.players:
            if slot.idx!=None and slot.mixer.sounds[slot.idx]["lp_blend"]<0.5:
                slot.Btoggle_fx(None)

    def __init__(self, mixer, GUI,parent_frame,pos):
        self.parent_frame=parent_frame
        self.GUI=GUI
        self.mixer=mixer

        frame=ttk.Frame(parent_frame)
        frame.grid(row=pos[0],column=pos[1])
        parent_frame.rowconfigure(pos[0],weight=1)
        parent_frame.columnconfigure(pos[1],weight=1)

        self.frame=frame

        frame.rowconfigure(0,weight=1)
        frame.columnconfigure(0,weight=1)
        frame.columnconfigure(1,weight=1)
        frame.columnconfigure(2,weight=1)
        frame.columnconfigure(3,weight=1)
        frame.columnconfigure(4,weight=1)
        self.frame=frame

        self.pause_black_image=ImageTk.PhotoImage(Image.open("../images/pause_black.png").resize((self.img_size,self.img_size)))

        self.play_button=ttk.Label(frame, image=self.pause_black_image)
        self.play_button.grid(column=0, row=0,padx=self.padx)
        self.play_button.bind("<Button-1>", self.Bpause_play)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((self.img_size,self.img_size)))
        self.noFx_image=ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((self.img_size,self.img_size)))
        self.fx_button=ttk.Label(frame, image=self.fx_image)
        self.fx_button.grid(column=1, row=0,padx=self.padx)
        self.fx_button.bind("<Button-1>", self.Benable_fx)
        self.noFx_button=ttk.Label(frame, image=self.noFx_image)
        self.noFx_button.grid(column=2, row=0,padx=self.padx)
        self.noFx_button.bind("<Button-1>", self.Bdisable_fx)

        self.output_panel = ttk.Frame(frame)
        self.output_panel.grid(row=0,column=3,padx=15)
        self.output_panel.rowconfigure(0,weight=1)
        self.output_panel.rowconfigure(1,weight=1)
        self.output_panel.columnconfigure(0,weight=1)

        self.selected_device = tk.StringVar()
        self.device_list={mixer.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(mixer.p.get_host_api_info_by_index(0).get("deviceCount")) if mixer.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
        self.device_selector=ttk.Combobox(self.output_panel,width=15, values=list(self.device_list.keys()),\
                                          textvariable=self.selected_device,justify='center',state="readonly")
        self.device_selector.grid(column=0,row=1)
        def device_selected(event):
            self.device_selector["state"]="disabled"
            new_device=self.selected_device.get()
            # update device list
            #self.device_list={mixer.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(mixer.p.get_host_api_info_by_index(0).get("deviceCount")) if mixer.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
            #self.device_selector["values"]=list(self.device_list.keys())

            self.mixer.stream.stop_stream()
            self.mixer.stream.close()
            self.mixer.stream=self.mixer.p.open(format=self.mixer.p.get_format_from_width(self.mixer.info["sample_width"]),
                                    channels=self.mixer.info["channels"], 
                                    rate=self.mixer.info["rate"],
                                    output=True,
                                    stream_callback=self.mixer.callback,
                                    frames_per_buffer=1024*5,
                                    output_device_index=self.device_list[new_device])
            self.device_selector["state"]="normal"
        
        def device_list_opened(event):
            # update device list
            self.device_list={mixer.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(mixer.p.get_host_api_info_by_index(0).get("deviceCount")) if mixer.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
            self.device_selector["values"]=list(self.device_list.keys())

        self.device_selector.bind('<<ComboboxSelected>>', device_selected)
        self.device_selector.bind('<Return>', device_selected)
        self.device_selector.bind("<Enter>", device_list_opened)
        self.device_selector.set("Default Output Device")

        ## Volume Slider
        def slider_changed(event):
            self.mixer.master_vol=float(event)

        self.slider = ttk.Scale(self.output_panel, length=120, from_=0,to=1,orient='horizontal',command=slider_changed)
        self.slider.grid(column=0,row=0)
        self.slider.set(1.0)
        
padding=30
cell_width=3*230
cell_height=100
bottom_row_offset=30
text_offset=10
class GUI:
    def update_filelists(self):
        for player in self.players:
            player.sound_selector["values"]=get_mp3s_in_dir(player.search_dir,True,True)

    def __init__(self,sound_info):
        mixer=SoundMixer({"rate":48000,"channels":2,"sample_width":2})
        self.mixer=mixer

        root = tk.Tk()
        style= ttk.Style()
        root.title('SLayer 2.0')
        #root.resizable(False, False)
        self.root=root
        self.cells=0
        self.entities=[]
        
        root.columnconfigure(0,weight=1)
        for i in range(4):
            root.rowconfigure(i,weight=1)
        style.configure('Custom.TLabelframe.Label', font=("Futura", 20))
        #frame=ttk.Frame(self.root,width=cell_width, height=cell_height)
        #frame.pack()
        #frame.place(x=x*cell_width+x*padding+2*padding,y=y*(cell_height+padding-text_offset)-text_offset+padding)
        title=ttk.Label(root,text="SLayer 2.0",font=("LEMON MILK", 25,"bold"))
        music_frame=ttk.LabelFrame(root,text="Music (Non-Diegetic)",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        ambient_frame=ttk.LabelFrame(root,text="Ambient",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        fx_frame=ttk.LabelFrame(root,text="Effects",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        master_frame=ttk.Frame(root)

        title.pack(pady=(padding/2,padding/4))
        music_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        ambient_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        fx_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        master_frame.pack(padx=padding,pady=(padding/2,padding),fill=tk.BOTH,expand=True)
        #title.grid(column=0,row=0,pady=(padding/2,padding/4))
        #music_frame.grid(column=0,row=1,padx=padding,pady=(padding/2,padding/2))
        #ambient_frame.grid(column=0,row=2,padx=padding,pady=(padding/2,padding/2))
        #fx_frame.grid(column=0,row=3,padx=padding,pady=(padding/2,padding))

        self.players=[  SoundController(mixer,self,music_frame,(0,0),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(0,1),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(0,2),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(0,3),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(1,0),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(1,1),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(1,2),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        SoundController(mixer,self,music_frame,(1,3),"../music/non-diegetic/",False,max_minutes_categories[0]),
                        
                        SoundController(mixer,self,ambient_frame,(0,0),"../music/diegetic/",max_minutes_categories[1]),
                        SoundController(mixer,self,ambient_frame,(0,1),"../music/diegetic/",max_minutes_categories[1]),
                        SoundController(mixer,self,ambient_frame,(0,2),"../music/diegetic/",max_minutes_categories[1]),
                        SoundController(mixer,self,ambient_frame,(0,3),"../music/diegetic/",max_minutes_categories[1]),
                        
                        SoundController(mixer,self,fx_frame,(0,0),"../music/diegetic/",max_minutes_categories[2]),
                        SoundController(mixer,self,fx_frame,(0,1),"../music/diegetic/",max_minutes_categories[2]),
                        SoundController(mixer,self,fx_frame,(0,2),"../music/diegetic/",max_minutes_categories[2]),
                        SoundController(mixer,self,fx_frame,(0,3),"../music/diegetic/",max_minutes_categories[2]),
                ]
        self.master_controller=MasterController(mixer,self,master_frame,(0,0))

        root.protocol("WM_DELETE_WINDOW", self.close)
        root.mainloop()
        
    def __enter__(self):
        return self
    def close(self):
        self.root.destroy()
        self.mixer.close()
    def __exit__(self,type,value,b):
        self.close()

if __name__=="__main__":
    GUI({"rate":48000,"channels":2,"sample_width":2})
    #with GUI({"rate":48000,"channels":2,"sample_width":2}) as gui:
    #    time.sleep(500)
    
    exit(0)
    with SoundMixer({"rate":48000,"channels":2,"sample_width":2}) as SM:    
        SM.load_path("../music/non-diegetic/mystery/",max_minutes=10,create_lp=True)
        SM.load_path("../music/diegetic/ambience/Medieval_City_Realistic_Ambience_1_Hour_dnd.mp3",max_minutes=2,create_lp=True)
        
        if True:
            for i in range(30):
                print("toggling fx")
                SM.toggle_lp(0)
                SM.toggle_lp(1)
                time.sleep(6)
                #SM.set_volume(0,0.1)
                #print("lowering volume")
                #time.sleep(2)
                #SM.set_volume(0,1.0)
                #print("raising volume")
                #time.sleep(2)
                print("toggling fx")
                SM.toggle_lp(0)
                SM.toggle_lp(1)
                time.sleep(6)
                #print("toggling play")
                #SM.toggle_play(0)
                #time.sleep(3)
                #print("toggling play")
                #SM.toggle_play(0)
                #time.sleep(3)
    print("finished")