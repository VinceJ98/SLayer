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
    return files

class SoundController:
    img_size=50
    padx=0
    combobox_width=20
    ## Play Button
    def toggle(self,event=None):
        if not self.busy and self.disc is not None:
            # we are pausing
            if interpret_state(self.disc)["main"] in ("pausing","paused"):
                self.play_button["image"]=self.pause_image
            else:
                self.play_button["image"]=self.play_image    
            self.disc.toggle()
            
    ## FX Button
    def toggle_lp(self,event=None):
        if not self.busy and self.disc is not None:
            if interpret_state(self.disc)["lp"] in ("inactive","deactivating"):
                self.fx_button["image"]=self.fx_image
            else:
                self.fx_button["image"]=self.noFx_image
            self.disc.toggle_lp()

    def __init__(self, player, parent_frame, pos, search_dir="../music/", has_lp=True):
        self.player=player
        self.parent_frame=parent_frame
        self.search_dir=search_dir
        self.has_lp=has_lp

        self.disc=None
        self.busy=False


        frame=ttk.Frame(parent_frame)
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
                        files=random.sample(files, len(files))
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
                    self.sound_selector.grid_remove()

                except Exception as e:
                    print("There was a problem loading {}. File was not loaded.\n Exception: {}".format(title,e))
                    self.busy=False 
                    self.disc=None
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
        self.play_button.bind("<Button-1>", self.toggle)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((self.img_size,self.img_size)))
        self.noFx_image=ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((self.img_size,self.img_size)))
        self.fx_disabled_image =ImageTk.PhotoImage(Image.open("../images/fx_grey.png").resize((self.img_size,self.img_size)))
        self.fx_button=ttk.Label(frame, image=self.fx_disabled_image)
        if self.has_lp:
            self.fx_button.grid(column=1, row=1,padx=self.padx)
            self.fx_button.bind("<Button-1>", self.toggle_lp)

        ## Volume Slider
        def slider_changed(event):
            if not self.busy and self.disc is not None:
                self.disc.volume=float(event)

        self.slider = ttk.Scale(frame,from_=0,to=1,orient='horizontal',command=slider_changed)
        self.slider.grid(column=2,row=1,padx=self.padx)
        self.slider.set(0.5)
        self.slider["state"]="disabled"
        
        ## Remove Button
        def remove_slot(event):
            if not self.busy and self.disc is not None:
                # remove song
                self.player.remove(self.disc)
                self.disc=None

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

    def __init__(self, player, GUI, parent_frame, pos):
        self.player=player
        self.parent_frame=parent_frame
        self.GUI=GUI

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
        self.play_button.bind("<Button-1>", self.pause_play)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((self.img_size,self.img_size)))
        self.noFx_image=ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((self.img_size,self.img_size)))
        self.fx_button=ttk.Label(frame, image=self.fx_image)
        self.fx_button.grid(column=1, row=0,padx=self.padx)
        self.fx_button.bind("<Button-1>", self.toggle_lp)
        
        self.noFx_button=ttk.Label(frame, image=self.noFx_image)
        self.noFx_button.grid(column=2, row=0,padx=self.padx)
        self.noFx_button.bind("<Button-1>", self.toggle_adavol)

        self.output_panel = ttk.Frame(frame)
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

        self.slider = ttk.Scale(self.output_panel, length=120, from_=0,to=1,orient='horizontal',command=slider_changed)
        self.slider.grid(column=4,row=0)
        self.slider.set(0.5)

        ## Volume Slider
        def wavering_slider_changed(event):
            self.player.set_wavering_amplitude(0.7*float(event))

        self.wavering_slider = ttk.Scale(self.output_panel, length=120, from_=0,to=1,orient='horizontal',command=wavering_slider_changed)
        self.wavering_slider.grid(column=4,row=1)
        self.wavering_slider.set(0.5)
        
padding=30
cell_width=3*230
cell_height=100
bottom_row_offset=30
text_offset=10

class GUI:
    def update_filelists(self):
        for slot in self.slots:
            slot.sound_selector["values"]=get_mp3s_in_dir(slot.search_dir,True,True)

    def __init__(self):
        self.player=Record_Player()

        root = tk.Tk()
        style= ttk.Style()
        root.title('SLayer 3.0')

        self.root=root
        self.cells=0
        self.entities=[]
        
        root.columnconfigure(0,weight=1)
        for i in range(4):
            root.rowconfigure(i,weight=1)

        try:
            style.theme_use("aqua")
        except:
            print("Sytle 'aqua' not available. Reverting to system-default style - UI look may differ from the intended user experience.")

        style.configure('Custom.TLabelframe.Label', font=("Futura", 20))

        title=ttk.Label(root,text="SLayer 3.0", font=("LEMON MILK", 25,"bold"))
        music_frame=ttk.LabelFrame(root,text="Music (Non-Diegetic)",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        ambient_frame=ttk.LabelFrame(root,text="Ambient",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        fx_frame=ttk.LabelFrame(root,text="Effects",style="Custom.TLabelframe",labelanchor="n",relief=tk.SUNKEN)
        master_frame=ttk.Frame(root)

        title.pack(pady=(padding/2,padding/4))
        music_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        ambient_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        fx_frame.pack(padx=padding,pady=(padding/2,padding/2),fill=tk.BOTH,expand=True)
        master_frame.pack(padx=padding,pady=(padding/2,padding),fill=tk.BOTH,expand=True)

        self.slots=[    SoundController(self.player,music_frame,(0,0),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(0,1),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(0,2),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(0,3),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,0),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,1),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,2),"../music/non-diegetic/",False),
                        SoundController(self.player,music_frame,(1,3),"../music/non-diegetic/",False),
                        
                        SoundController(self.player,ambient_frame,(0,0),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(0,1),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(0,2),"../music/diegetic/"),
                        SoundController(self.player,ambient_frame,(0,3),"../music/diegetic/"),
                        
                        SoundController(self.player,fx_frame,(0,0),"../music/diegetic/"),
                        SoundController(self.player,fx_frame,(0,1),"../music/diegetic/"),
                        SoundController(self.player,fx_frame,(0,2),"../music/diegetic/"),
                        SoundController(self.player,fx_frame,(0,3),"../music/diegetic/"),
                ]
        self.master_controller=MasterController(self.player,self,master_frame,(0,0))

        root.protocol("WM_DELETE_WINDOW", self.close)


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