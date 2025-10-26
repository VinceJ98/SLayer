## TODO
# - Improved Playlist Player UI (jump forward and backward, song title display)
# - Scalable UI
# - Song Browser with Tagging Functionality
# - Windows safe port (UI look and command line functionalities!)

# -> C++ port (fmod, qt, qtquick/qml)
# lost features from v2: two channel, max_minutes clipping, random starting point, yt-dlp integration

import os,random,time
import numpy as np
from threading import Thread
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
import subprocess

from Record_Player import Record_Player, Record_Disc, Song, interpret_state

# play/pause, fx, crossfade
fade_times_default=(2,2,5)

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
    return sorted(files)

class SoundController:
    img_size=50
    padx=0
    combobox_width=200
    ## Play Button
    def toggle(self,event=None):
        if not self.busy and self.disc is not None:
            # we are pausing
            if interpret_state(self.disc)["main"] in ("pausing","paused"):
                self.play_button.configure(image=self.pause_image)
            else:
                self.play_button.configure(image=self.play_image)    
            self.disc.toggle()
            
    ## FX Button
    def toggle_lp(self,event=None):
        if not self.busy and self.disc is not None:
            if interpret_state(self.disc)["lp"] in ("inactive","deactivating"):
                self.fx_button.configure(image=self.fx_image)
            else:
                self.fx_button.configure(image=self.noFx_image)
            self.disc.toggle_lp()

    def __init__(self, player, parent_frame, pos, search_dir="../music/", has_lp=True):
        self.player=player
        self.parent_frame=parent_frame
        self.search_dir=search_dir
        self.has_lp=has_lp

        self.disc=None
        self.busy=False


        frame=ctk.CTkFrame(parent_frame,fg_color="transparent")
        frame.grid(row=pos[0],column=pos[1])
        parent_frame.rowconfigure(pos[0],weight=1)
        parent_frame.columnconfigure(pos[1],weight=1)
        
        frame.rowconfigure(0,weight=1)
        frame.rowconfigure(1,weight=1)
        frame.columnconfigure(0,weight=1)
        frame.columnconfigure(1,weight=1)
        frame.columnconfigure(2,weight=1)
        frame.columnconfigure(3,weight=1)
        self.frame=frame
        
        def sound_selected(event):

            def thr_handle_selection(entry):
                self.busy=True
                # disable UI for loading
                self.slider.configure(state="disabled")
                self.play_button.configure(image=self.play_disabled_image)
                self.fx_button.configure(image=self.fx_disabled_image)
                self.remove_button.configure(image=self.remove_disabled_image)
                self.sound_selector.configure(state="disabled")

                try:
                    path="{}{}".format(self.search_dir,entry)
                    title=entry
                    if not entry[-1]=="/":
                        path+=".mp3"
                    else:
                        path=path[:-1]

                    # if path is a file
                    if os.path.isfile(path):
                        self.disc=Record_Disc(
                                    songs=[Song(path,has_lp=self.has_lp,blocking_load=True),],
                                    fade_times=fade_times_default
                                )
                    # if path is a folder
                    elif os.path.isdir(path):
                        files=get_mp3s_in_dir(path)
                        # random shuffling
                        random.shuffle(files)
                        # load the first file in memory and save the other paths for later
                        self.disc=Record_Disc(
                                    songs=[Song(file,has_lp=self.has_lp,blocking_load=True) for file in files],
                                    fade_times=fade_times_default
                                )
                    else:
                        raise Exception("Given path {} is neither a directory nor a file!".format(path))
                    self.player.add(self.disc)
                    
                    # change selection box to a cleaned up title-label
                    if title[-1]=="/":
                        nice_title=title.split("/")[-2].replace("_"," ")+"/"
                    else:
                        nice_title=title.split("/")[-1].replace("_"," ")
                    if len(nice_title)>20:
                        nice_title=nice_title[:20]+"..."
                    self.sound_title.configure(text=nice_title)
                    self.sound_title.grid(column=0,row=0,columnspan=4,pady=10)
                    self.sound_selector.grid_forget()

                except Exception as e:
                    print("There was a problem loading {}. File was not loaded.\n Exception: {}".format(title,e))
                    self.busy=False 
                    self.disc=None
                    self.sound_selector.configure(state="normal")
                    return

                # reset UI
                self.play_button.configure(image=self.play_image)
                self.fx_button.configure(image=self.noFx_image)
                self.remove_button.configure(image=self.remove_image)
                self.slider.configure(state="normal")
                self.sound_selector.configure(state="normal")

                self.busy=False 
                self.slider.set(0.5)
                slider_changed(0.5)

                return

            if not self.busy:
                entry=self.selected_sound.get()
                thr = Thread(target=thr_handle_selection,args=(entry,))
                thr.start()

        self.selected_sound = tk.StringVar()
        self.sound_selector=ctk.CTkComboBox(frame,width=self.combobox_width, values=get_mp3s_in_dir(self.search_dir,True,True),
                                            variable=self.selected_sound, command=sound_selected)
        self.sound_title=ctk.CTkLabel(frame,text="Placeholder",font=("Futura", 15))
        self.sound_selector.grid(column=0,row=0,columnspan=4,pady=10)

        #self.sound_selector.bind('<<ComboboxSelected>>', sound_selected)
        #self.sound_selector.bind('<Return>', sound_selected)

        self.play_image =ctk.CTkImage(Image.open("../icons/play_blue.png"),size=(self.img_size,self.img_size))
        self.pause_image=ctk.CTkImage(Image.open("../icons/pause_black.png"),size=(self.img_size,self.img_size))
        self.play_disabled_image =ctk.CTkImage(Image.open("../icons/play_grey.png"),size=(self.img_size,self.img_size))
        self.pause_disabled_image=ctk.CTkImage(Image.open("../icons/pause_grey.png"),size=(self.img_size,self.img_size))

        self.play_button=ctk.CTkLabel(frame, text=None, image=self.play_disabled_image)
        self.play_button.grid(column=0, row=1,padx=self.padx)
        self.play_button.bind("<Button-1>", self.toggle)

        self.fx_image =ctk.CTkImage(Image.open("../icons/fx_blue.png"),size=(self.img_size,self.img_size))
        self.noFx_image=ctk.CTkImage(Image.open("../icons/fx_black.png"),size=(self.img_size,self.img_size))
        self.fx_disabled_image =ctk.CTkImage(Image.open("../icons/fx_grey.png"),size=(self.img_size,self.img_size))
        self.fx_button=ctk.CTkLabel(frame, text=None, image=self.fx_disabled_image)
        if self.has_lp:
            self.fx_button.grid(column=1, row=1,padx=self.padx)
            self.fx_button.bind("<Button-1>", self.toggle_lp)

        ## Volume Slider
        def slider_changed(event):
            if not self.busy and not self.disc is None:
                self.disc.volume=float(event)

        self.slider = ctk.CTkSlider(frame,width=100,from_=0,to=1,orientation='horizontal',command=slider_changed)
        self.slider.grid(column=2,row=1,padx=self.padx)
        self.slider.set(0.5)
        self.slider.configure(state="disabled")
        
        ## Remove Button
        def remove_slot(event):
            def thr_remove_slot():
                # remove song
                self.player.remove(self.disc)
                self.disc=None

                # reset UI
                self.play_button.configure(image=self.play_disabled_image)
                self.fx_button.configure(image=self.fx_disabled_image)
                self.remove_button.configure(image=self.remove_disabled_image)
                self.slider.set(0.5)
                self.slider.configure(state="disabled")

                # change title-label to selection box
                self.sound_title.grid_forget()
                self.selected_sound.set("")
                self.sound_selector.grid(column=0,row=0,columnspan=4,pady=10)

            if not self.busy and self.disc is not None:
                thr = Thread(target=thr_remove_slot)
                thr.start()

        self.remove_image =ctk.CTkImage(Image.open("../icons/quit.png"),size=(self.img_size,self.img_size))
        self.remove_disabled_image =ctk.CTkImage(Image.open("../icons/quit_grey.png"),size=(self.img_size,self.img_size))
        self.remove_button=ctk.CTkLabel(frame, text=None, image=self.remove_disabled_image)
        self.remove_button.grid(column=3, row=1,padx=self.padx)
        self.remove_button.bind("<Button-1>", remove_slot)

class MasterController:
    img_size=50
    padx=5
    combobox_width=20
    ## Play Button
    def pause_play(self,event):
        for slot in self.GUI.slots:
            if interpret_state(slot.disc)["main"] in ("playing","starting"):
                slot.toggle()
            
    ## FX Button
    def toggle_lp(self,event):
        for slot in self.GUI.slots:
            if slot.disc is not None:
                slot.toggle_lp()

    def disable_lp(self,event):
        for slot in self.GUI.slots:
            if interpret_state(slot.disc)["lp"] in ("active", "activating"):
                slot.toggle_lp()

    def enable_lp(self,event):
        for slot in self.GUI.slots:
            if interpret_state(slot.disc)["lp"] in ("inactive","deactivating"):
                slot.toggle_lp()

    def toggle_adavol(self,event):
        self.player.set_adavol(not self.player.has_adavol)
        if self.player.has_adavol:
            self.adavol_button.configure(image=self.adavol_blue_image)
        else:
            self.adavol_button.configure(image=self.adavol_black_image)


    def __init__(self, player, GUI, parent_frame, pos):
        self.player=player
        self.parent_frame=parent_frame
        self.GUI=GUI

        frame=ctk.CTkFrame(parent_frame, fg_color="transparent")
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

        self.pause_black_image=ctk.CTkImage(Image.open("../icons/pause_blue.png"),size=(self.img_size,self.img_size))
        self.play_button=ctk.CTkLabel(frame, text=None, image=self.pause_black_image)
        self.play_button.grid(column=0, row=0,padx=self.padx)
        self.play_button.bind("<Button-1>", self.pause_play)

        self.fx_image =ctk.CTkImage(Image.open("../icons/fx_toggle.png"),size=(self.img_size,self.img_size))
        self.fx_button=ctk.CTkLabel(frame, text=None, image=self.fx_image)
        self.fx_button.grid(column=1, row=0,padx=self.padx)
        self.fx_button.bind("<Button-1>", self.toggle_lp)
        
        self.adavol_black_image=ctk.CTkImage(Image.open("../icons/av_black.png"),size=(self.img_size,self.img_size))
        self.adavol_blue_image=ctk.CTkImage(Image.open("../icons/av_blue.png"),size=(self.img_size,self.img_size))
        self.adavol_button=ctk.CTkLabel(frame, text=None, image=self.adavol_blue_image if self.player.has_adavol else self.adavol_black_image)
        self.adavol_button.grid(column=2, row=0,padx=self.padx)
        self.adavol_button.bind("<Button-1>", self.toggle_adavol)

        self.output_panel = ctk.CTkFrame(frame, fg_color="transparent")
        self.output_panel.grid(row=0,column=3,padx=15)
        self.output_panel.rowconfigure(0,weight=1)
        self.output_panel.rowconfigure(1,weight=1)
        self.output_panel.columnconfigure(0,weight=1)

        """
        self.selected_device = tk.StringVar()
        self.device_list={player.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(player.p.get_host_api_info_by_index(0).get("deviceCount")) if player.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
        self.device_selector=ttk.Combobox(self.output_panel,width=15, values=list(self.device_list.keys()),\
                                          textvariable=self.selected_device,justify='center',state="readonly")
        self.device_selector.grid(column=0,row=1)
        def device_selected(event):
            self.device_selector["state"]="disabled"
            new_device=self.selected_device.get()
            # update device list
            #self.device_list={player.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(player.p.get_host_api_info_by_index(0).get("deviceCount")) if player.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
            #self.device_selector["values"]=list(self.device_list.keys())

            self.player.stream.stop_stream()
            self.player.stream.close()
            self.player.stream=self.player.p.open(format=self.player.p.get_format_from_width(self.player.info["sample_width"]),
                                    channels=self.player.info["channels"], 
                                    rate=self.player.info["rate"],
                                    output=True,
                                    stream_callback=self.player.callback,
                                    frames_per_buffer=chunk_size,
                                    output_device_index=self.device_list[new_device])
            self.device_selector["state"]="normal"
        
        def device_list_opened(event):
            # update device list
            self.device_list={player.p.get_device_info_by_host_api_device_index(0, i).get('name'):i for i in range(player.p.get_host_api_info_by_index(0).get("deviceCount")) if player.p.get_device_info_by_host_api_device_index(0, i).get('maxInputChannels') == 0}
            self.device_selector["values"]=list(self.device_list.keys())

        self.device_selector.bind('<<ComboboxSelected>>', device_selected)
        self.device_selector.bind('<Return>', device_selected)
        self.device_selector.bind("<Enter>", device_list_opened)
        self.device_selector.set("Default Output Device")
        """

        ## Volume Slider
        def slider_changed(event):
            self.player.master_vol=float(event)

        self.speaker_image=ctk.CTkImage(Image.open("../icons/speaker.png"),size=(self.img_size//2,self.img_size//2))
        self.speaker_label = ctk.CTkLabel(self.output_panel, text = "", image = self.speaker_image)
        self.speaker_label.grid(column=4, row=0,pady=(0,4))
        self.slider = ctk.CTkSlider(self.output_panel, width=120, from_=0,to=1,orientation='horizontal',command=slider_changed)
        self.slider.grid(column=5,row=0,pady=(0,4))
        self.slider.set(0.5)
        slider_changed(0.5)

        ## Wavering Slider
        def wavering_slider_changed(event):
            self.player.set_wavering_amplitude(0.7*float(event))

        self.wave_image=ctk.CTkImage(Image.open("../icons/wave.png"),size=(self.img_size//2,self.img_size//2))
        self.wave_label = ctk.CTkLabel(self.output_panel, text = "", image = self.wave_image)
        self.wave_label.grid(column=4, row=1,pady=(0,4))
        self.wavering_slider = ctk.CTkSlider(self.output_panel, width=120, from_=0,to=1,orientation='horizontal',command=wavering_slider_changed)
        self.wavering_slider.grid(column=5,row=1,pady=(0,4))
        self.wavering_slider.set(0.5)
        wavering_slider_changed(0.5)
        
padding=16

class GUI:
    def update_filelists(self):
        for slot in self.slots:
            slot.sound_selector["values"]=get_mp3s_in_dir(slot.search_dir,True,True)

    def __init__(self):
        self.player=Record_Player()

        root = ctk.CTk()
        style= ttk.Style()
        root.title('SLayer 3.0')

        self.root=root
        self.cells=0
        self.entities=[]
        
        root.columnconfigure(0,weight=1)
        for i in range(4):
            root.rowconfigure(i,weight=1)

        #try:
            #style.theme_use("classic")
        #except:
        #    print("Sytle 'aqua' not available. Reverting to system-default style - UI look may differ from the intended user experience.")

        # Import the tcl file
        #root.tk.call("source", "../sun-valley-theme/sun-valley.tcl")
        # Then set the theme you want with the set_theme procedure
        #root.tk.call("set_theme", "dark")
        #style.theme_use("sun-valley-dark")

        #import sv_ttk
        # This is where the magic happens
        #sv_ttk.set_theme("dark")

        title=ctk.CTkLabel(root,text="SLayer 3.1", font=("LEMON MILK", 25,"bold"))
        music_frame=ctk.CTkFrame(root)#,text="Music (Non-Diegetic)",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        ambient_frame=ctk.CTkFrame(root)#,text="Ambient",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        #effects_frame=ctk.CTkFrame(root)#,text="Effects",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        master_frame=ctk.CTkFrame(root,fg_color="transparent")

        title.pack(pady=(padding,padding))
        music_frame.pack(padx=2*padding,pady=padding,fill=tk.BOTH,expand=True)
        ambient_frame.pack(padx=2*padding,pady=padding,fill=tk.BOTH,expand=True)
        #effects_frame.pack(padx=padding,pady=padding,fill=tk.BOTH,expand=True)
        master_frame.pack(padx=2*padding,pady=padding,fill=tk.BOTH,expand=True)

        
        music_label=ctk.CTkLabel(music_frame,text="Music (Non-Diegetic)",font=("Futura", 20))
        music_label.grid(row=0,column=0,columnspan=4,pady=(padding,padding/2))

        ambient_label=ctk.CTkLabel(ambient_frame,text="Ambient and Effects",font=("Futura", 20))
        ambient_label.grid(row=0,column=0,columnspan=4,pady=(padding,padding/2))

        #effects_label=ctk.CTkLabel(effects_frame,text="Effects",font=("Futura", 20))
        #effects_label.grid(row=0,column=0,columnspan=4,pady=padding)
        #music_frame.grid_columnconfigure(0,weight=1)

        self.slots=[    SoundController(self.player,music_frame,(1,0),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,1),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,2),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,3),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(2,0),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(2,1),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(2,2),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(2,3),"../music/non-diegetic/",False),
                        
                        SoundController(self.player,ambient_frame,(1,0),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(1,1),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(1,2),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(1,3),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(2,0),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(2,1),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(2,2),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(2,3),"../music/diegetic/"),
                        
                        #SoundController(self.player,effects_frame,(1,0),"../music/diegetic/"),
                        #SoundController(self.player,effects_frame,(1,1),"../music/diegetic/"),
                        #SoundController(self.player,effects_frame,(1,2),"../music/diegetic/"),
                        #SoundController(self.player,effects_frame,(1,3),"../music/diegetic/"),
                ]
        self.master_controller=MasterController(self.player,self,master_frame,(0,0))

        root.protocol("WM_DELETE_WINDOW", self.close)

        root.state("zoomed")
        root.mainloop()
    
    def close(self):
        self.root.destroy()
        self.player.close()       
    def __enter__(self):
        return self
    def __exit__(self,type,value,b):
        self.close()

if __name__=="__main__":
    GUI()