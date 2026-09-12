## TODO
# - Fix too long Song-Titles
# - Create Plaliyst from selecting multiple entries
# - Improved Playlist Player UI (jump forward and backward, song title display)
# - Scalable UI

# -> C++ port (fmod, qt, qtquick/qml)
# lost features from v2: two channel, max_minutes clipping, random starting point, yt-dlp integration


import os,sys,random,time
import numpy as np
from threading import Thread
from PIL import Image, ImageTk
import tkinter as tk
import customtkinter as ctk
ctk.set_appearance_mode("Dark")
import pathlib as pl

from Record_Player import Record_Player, Record_Disc, Song, interpret_state
#from Song_Selector_Tags import Song_Selector, get_mp3s_in_dir
from Song_Selector_Folders import Song_Selector, get_mp3s_in_dir

# play/pause, fx, crossfade
fade_times_default=(2,2,5)

if hasattr(sys, '_MEIPASS'):
    base_path = sys._MEIPASS
elif getattr(sys, 'frozen', False):
    base_path = os.path.dirname(sys.executable)
else:
    base_path = os.path.dirname(os.path.abspath(__file__))

resource_folder=os.path.join(base_path,"resources")

music_colors=ctk.ThemeManager.theme["CTkButton"]["fg_color"]
ambience_colors=("#408C44","#275429")
area_colors=['gray90', 'gray12']

class Sound_Controller(ctk.CTkFrame):
    img_size=40
    small_img_size=40//1.7
    default_padding=5
    #height=60

    fontsize=18
    use_wavering_amplitude=0.55
    custom_title_set=False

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
        if not self.busy and self.disc is not None and self.disc.has_lp:
            if interpret_state(self.disc)["lp"] in ("inactive","deactivating"):
                self.fx_button.configure(image=self.fx_image)
            else:
                self.fx_button.configure(image=self.noFx_image)
            self.disc.toggle_lp()

    def toggle_type(self,event=None):
        self.is_ambience= not self.is_ambience
        if self.is_ambience:
            #self.type_indicator_button.configure(image=self.ambience_indicator_image)
            if self.disc is not None:
                self.disc.wavering_phase=0.0 # reset to start to avoid sudden volume change when switched on
                self.disc.wavering_amplitude=self.use_wavering_amplitude

        else:
            #self.type_indicator_button.configure(image=self.music_indicator_image)
            if self.disc is not None:
                self.disc.wavering_amplitude=0.0

        self.refresh_type_ui(clicked=True)
   
    def refresh_type_ui(self,clicked=False):
        if self.is_ambience:
            self.play_image = self.play_image_black
            self.pause_image = self.pause_image_green
            self.fx_image = self.fx_image_green
            self.slider.configure(button_color=ambience_colors[0],
                                  button_hover_color=ambience_colors[1])
        else:
            self.play_image = self.play_image_black
            self.pause_image = self.pause_image_blue
            self.fx_image = self.fx_image_blue
            self.slider.configure(button_color=ctk.ThemeManager.theme["CTkSlider"]["button_color"],
                                  button_hover_color=ctk.ThemeManager.theme["CTkSlider"]["button_hover_color"])

        self.type_switch.configure(text="Ambience" if self.is_ambience else "Music",text_color=ambience_colors[clicked] if self.is_ambience else music_colors[clicked])

        # switch icons if we are currently showing colored variants
        if not self.busy and self.disc is not None:
            if not interpret_state(self.disc)["main"] in ("pausing","paused"):
                self.play_button.configure(image=self.pause_image)
            if self.disc.has_lp:
                if interpret_state(self.disc)["lp"] not in ("inactive","deactivating"):
                    self.fx_button.configure(image=self.fx_image)

    # I now this is a pretty bad way to handle it, but fetching widths from element positions 
    # has proved unreliable due to updates not executing predictably
    # (using self.type_switch.winfo_x()-self.sound_title.winfo_x() - self.default_padding - (self.type_switch.winfo_reqwidth()-self.type_switch.winfo_width()))
    def get_available_title_width(self):
        return 0.98*self.winfo_width() - \
                (2*self.default_padding + self.default_padding//2 + self.img_size\
                + (self.img_size + self.default_padding//2 if self.has_lp else 0)\
                + self.slider.winfo_reqwidth()\
                + (self.small_img_size+2*self.default_padding if self.is_playlist else 0)\
                + self.type_switch.winfo_reqwidth() + 2*self.default_padding\
                + self.img_size + 3*self.default_padding)

    def set_title(self,title):
        self.title=title
        self.after(0,lambda:self.fit_title())

    def fit_title(self):
        display_title=self.title
        title_width=self.title_font.measure(display_title)

        available_width = self.get_available_title_width()
        # try cutting playlist title first if theres not enough space
        if title_width>available_width and self.is_playlist and len(display_title.split(" - "))>1: 
            display_title=" - ".join(display_title.split(" - ")[1:])
            #display_title=display_title[:3]+". - "  + " - ".join(display_title.split(" - ")[1:])
            title_width=self.title_font.measure(display_title)

        if title_width>available_width: 
            while title_width>available_width and len(display_title)>1:
                display_title=display_title[:-1]
                title_width=self.title_font.measure(display_title+"...")
            display_title+="..."
        self.sound_title.configure(text=display_title)

    def edit_title(self):
        self.custom_title_set=True
        available_width=self.get_available_title_width()
        entry_field = ctk.CTkEntry(self.sound_title_frame,justify="center",fg_color="transparent",border_width=0,
                                    width=available_width if not available_width<=0 else self.sound_title.winfo_width(),height=self.sound_title.winfo_height(),font=self.title_font)
        entry_field.insert(0,self.sound_title.cget("text"))

        def confirm(event):
            entry_field.pack_forget()
            self.type_switch.pack_forget()
            
            self.sound_title.pack(side=tk.TOP,padx=5,pady=(2,0),expand=True)
            self.type_switch.pack(side=tk.TOP,pady=(3,0),fill="x")

            entry=entry_field.get()
            # revert on no changes or empty entry
            if not entry or entry==self.sound_title.cget("text"):
                self.custom_title_set=False
                self.set_title(self.disc.get_playing_title())
            else:
                self.set_title(entry)

        def escape(event):
            self.root.unbind_all("<Button-1>")
            entry_field.pack_forget()
            self.type_switch.pack_forget()
            
            self.sound_title.pack(side=tk.TOP,padx=5,pady=(2,0),expand=True)
            self.type_switch.pack(side=tk.TOP,pady=(3,0),fill="x")

            self.custom_title_set=False
            self.set_title(self.disc.get_playing_title())

        def outside_click(event):
            # Get widget's position relative to the root
            x, y = entry_field.winfo_rootx(), entry_field.winfo_rooty()
            width, height = entry_field.winfo_width(), entry_field.winfo_height()
            # Check if click is outside the widget
            if not (x <= event.x <= x + width and y <= event.y <= y + height):
                escape(event)


        # Bind left mouse click on the root window
        self.root.bind_all("<Button-1>", outside_click)

        self.sound_title.pack_forget()
        self.type_switch.pack_forget()
        entry_field.pack(side=tk.TOP,padx=5,pady=(2,0))
        self.type_switch.pack(side=tk.TOP,pady=(3,0),fill="x")
        entry_field.focus()
        self.root.after(100,lambda: entry_field.bind("<Return>", confirm) or entry_field.bind("<Escape>", escape))

    def __init__(self, root, gui, player, song_path, has_lp=True, is_ambience=False, *args, **kwargs):
        super().__init__(root,*args,**kwargs)

        self.root=root
        self.gui=gui
        self.player=player
        self.song_path=song_path
        self.has_lp=has_lp
        self.is_ambience=is_ambience

        self.disc=None
        self.busy=True

        self.is_playlist=self.song_path.is_dir()

        ## Create Elements

        # Playlist Control
        if self.is_playlist:
            self.playlist_control_frame=ctk.CTkFrame(self,fg_color="transparent")
            self.playlist_control_frame.rowconfigure(0,weight=1)
            self.playlist_control_frame.rowconfigure(1,weight=1)
            self.forward_image_black  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_black.png")),size=(self.small_img_size,self.small_img_size))
            self.forward_image_grey   = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_grey.png")),size=(self.small_img_size,self.small_img_size))
            self.backward_image_black  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_black.png")).rotate(180),size=(self.small_img_size,self.small_img_size))
            self.backward_image_grey   = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_grey.png")).rotate(180),size=(self.small_img_size,self.small_img_size))
            self.forward_button=ctk.CTkLabel(self.playlist_control_frame, text=None, image=self.forward_image_grey,height=0)
            self.backward_button=ctk.CTkLabel(self.playlist_control_frame, text=None, image=self.backward_image_grey,height=0)
            self.forward_button.bind("<Button-1>", lambda event: self.disc and self.disc.skip_forward())
            self.backward_button.bind("<Button-1>", lambda event: self.disc and self.disc.skip_backward())
            self.forward_button.grid(row=0,column=1)
            self.backward_button.grid(row=1,column=1)

        # Song Title
        self.title_font=ctk.CTkFont(family="Arial", size=self.fontsize)
        self.sound_title=ctk.CTkLabel(self,text=song_path.stem,font=self.title_font)
        self.sound_title.bind("<Double-Button-1>",lambda e: self.edit_title())
        
        # Remove Button
        def remove_slot(event):
            if not self.busy and self.disc is not None:
                self.destroy()
        self.remove_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"quit.png")),size=(self.img_size,self.img_size))
        self.remove_disabled_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"quit_grey.png")),size=(self.img_size,self.img_size))
        self.remove_button=ctk.CTkLabel(self, text=None, image=self.remove_disabled_image,padx=0,pady=0)
        self.remove_button.configure(image=self.remove_disabled_image)
        self.remove_button.bind("<Button-1>", remove_slot)
        
        # Volume Slider
        def slider_changed(event):
            if not self.busy and not self.disc is None:
                self.disc.volume=float(event)
        self.slider = ctk.CTkSlider(self,width=80+(self.small_img_size+2*self.default_padding if not self.is_playlist else 0.0),from_=0,to=1,orientation='horizontal',command=slider_changed)
        self.slider.set(0.5)
        self.slider.configure(state="disabled")

        # FX Button
        if self.has_lp:
            self.fx_image_blue =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_blue.png")),size=(self.img_size,self.img_size))
            self.fx_image_green =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_green.png")),size=(self.img_size,self.img_size))
            self.noFx_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_black.png")),size=(self.img_size,self.img_size))
            self.fx_disabled_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_grey.png")),size=(self.img_size,self.img_size))
            self.fx_button=ctk.CTkLabel(self, text=None, image=self.fx_disabled_image,padx=0,pady=0)
            self.fx_button.configure(image=self.fx_disabled_image)
            self.fx_button.bind("<Button-1>", self.toggle_lp)   

        # Play Button
        self.play_image_black  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"play_black.png")),size=(self.img_size,self.img_size))
        self.play_image_blue  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"play_blue.png")),size=(self.img_size,self.img_size))
        self.play_image_green = ctk.CTkImage(Image.open(os.path.join(resource_folder,"play_green.png")),size=(self.img_size,self.img_size))
        self.play_disabled_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"play_grey.png")),size=(self.img_size,self.img_size))
        self.pause_image_black=ctk.CTkImage(Image.open(os.path.join(resource_folder,"pause_black.png")),size=(self.img_size,self.img_size))
        self.pause_image_blue=ctk.CTkImage(Image.open(os.path.join(resource_folder,"pause_blue.png")),size=(self.img_size,self.img_size))
        self.pause_image_green=ctk.CTkImage(Image.open(os.path.join(resource_folder,"pause_green.png")),size=(self.img_size,self.img_size))
        self.pause_disabled_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"pause_grey.png")),size=(self.img_size,self.img_size))
        self.play_button=ctk.CTkLabel(self, text=None, image=self.play_disabled_image,padx=0,pady=0)
        self.play_button.bind("<Button-1>", self.toggle)

        # Type Label/Switch
        self.type_switch=ctk.CTkLabel(self, text="Ambience" if self.is_ambience else "Music",
                                        fg_color="transparent",
                                        text_color=ambience_colors[0] if self.is_ambience else music_colors[0],
                                        font=("Arial",self.fontsize//1.2),height=0)
        self.type_switch.bind("<Button-1>", command=self.toggle_type)
        self.type_switch.bind("<Leave>", lambda e: self.type_switch.configure(text_color=ambience_colors[0] if self.is_ambience else music_colors[0]))
        self.type_switch.bind("<Enter>", lambda e: self.type_switch.configure(text_color=ambience_colors[1] if self.is_ambience else music_colors[1]))
        

        ## Place Elements
        self.play_button.pack(side=tk.LEFT, padx=(2*self.default_padding,self.default_padding//2), pady=self.default_padding)
        if self.has_lp:
            self.fx_button.pack(side=tk.LEFT, padx=(self.default_padding//2,0), pady=self.default_padding)
        self.slider.pack(side=tk.LEFT, padx=0, pady=self.default_padding,ipadx=0)

        if self.is_playlist:
            self.playlist_control_frame.pack(side=tk.LEFT,padx=self.default_padding,pady=self.default_padding)
        self.sound_title.pack(side=tk.LEFT,padx=self.default_padding)
        
        self.remove_button.pack(side=tk.RIGHT, padx=(self.default_padding,2*self.default_padding), pady=self.default_padding,ipadx=0)
        self.type_switch.pack(side=tk.RIGHT,padx=self.default_padding, pady=self.default_padding)
        
        self.refresh_type_ui()
        self.set_title(song_path.stem)

        # load song
        thr = Thread(target=self.load_song,args=(self.song_path,))
        thr.start()

    def destroy(self):
        if self.disc is not None:
            self.player.remove(self.disc)
        super().destroy()
        self.gui.remove_controller(self)

    def load_song(self, path):
        try:
            # if path is a file
            if path.is_file():
                self.disc=Record_Disc(
                            songs=[Song(path,has_lp=self.has_lp,blocking_load=True,lp_dir=self.gui.lp_dir),],
                            fade_times=fade_times_default
                        )
            # if path is a folder
            elif path.is_dir():
                paths=get_mp3s_in_dir(path, return_subdirs=False)
                # random shuffling
                random.shuffle(paths)
                # load the first file in memory and save the other paths for later
                self.disc=Record_Disc(
                            songs=[Song(path,has_lp=self.has_lp,blocking_load=True,lp_dir=self.gui.lp_dir) for path in paths],
                            fade_times=fade_times_default,
                            #songchange_callback=lambda new_song: print(new_song.song_path)
                            songchange_callback=lambda new_song: self.set_title(self.song_path.stem + " - " + new_song.song_path.stem) if not self.custom_title_set else None
                        )
            else:
                raise Exception("Given path {} is neither a directory nor a file!".format(path))
            self.player.add(self.disc)

        except Exception as e:
            self.root.after(0,lambda: self.gui.show_error_message("A problem occured while loading \"{}\"\nUnable to open file...".format(path.name)))
            print("A problem occured while loading {} - Exception {}".format(path,e))
            self.root.after(0,self.destroy)
            return

        # activate UI
        self.disc.volume=float(0.5)
        self.disc.wavering_amplitude=self.use_wavering_amplitude if self.is_ambience else 0.0

        # dont change gui elements in a thread but delegate to the main thred
        def activate():
            if self.is_playlist:
                self.forward_button.configure(image=self.forward_image_black)
                self.backward_button.configure(image=self.backward_image_black)
            self.play_button.configure(image=self.play_image)
            if self.disc.has_lp:
                self.fx_button.configure(image=self.noFx_image)
            self.remove_button.configure(image=self.remove_image)
            self.slider.configure(state="normal")
            self.slider.set(0.5)
            self.busy=False

        self.root.after(5,activate)
        

class Master_Controller(ctk.CTkFrame):
    img_size=50
    hw_ratio=1/3.5
    default_width=260
    scale=1
    default_padding=15

    width=default_width * scale
    height=default_width*hw_ratio * scale

    ## Play Button
    def pause_play(self,event):
        for slot in self.GUI.controllers:
            if interpret_state(slot.disc)["main"] in ("playing","starting"):
                slot.toggle()
            
    ## FX Button
    def toggle_lp(self,event):
        for slot in self.GUI.controllers:
            if slot.is_ambience and slot.disc is not None:
                slot.toggle_lp()

    def disable_lp(self,event):
        for slot in self.GUI.controllers:
            if interpret_state(slot.disc)["lp"] in ("active", "activating"):
                slot.toggle_lp()

    def enable_lp(self,event):
        for slot in self.GUI.controllers:
            if interpret_state(slot.disc)["lp"] in ("inactive","deactivating"):
                slot.toggle_lp()

    def toggle_adavol(self,event):
        self.player.set_adavol(not self.player.has_adavol)
        if self.player.has_adavol:
            self.adavol_button.configure(image=self.adavol_blue_image)
        else:
            self.adavol_button.configure(image=self.adavol_black_image)


    def __init__(self, root, player, GUI,*args,**kwargs):
        super().__init__(root,*args,**kwargs, width=self.width, height=self.height)
        self.grid_propagate(False)
        self.player=player
        self.GUI=GUI

        self.rowconfigure(0,weight=1)
        self.columnconfigure(0,weight=1)
        self.columnconfigure(1,weight=1)
        self.columnconfigure(2,weight=1)
        self.columnconfigure(3,weight=1)

        self.pause_black_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"pause_blue.png")),size=(self.img_size,self.img_size))
        self.play_button=ctk.CTkLabel(self, text=None, image=self.pause_black_image)
        self.play_button.grid(column=0, row=0,padx=(self.default_padding,0))
        self.play_button.bind("<Button-1>", self.pause_play)

        self.fx_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_toggle_green.png")),size=(self.img_size,self.img_size))
        self.fx_button=ctk.CTkLabel(self, text=None, image=self.fx_image)
        self.fx_button.grid(column=1, row=0)
        self.fx_button.bind("<Button-1>", self.toggle_lp)
        
        #self.adavol_black_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"av_black.png")),size=(self.img_size,self.img_size))
        #self.adavol_blue_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"av_blue.png")),size=(self.img_size,self.img_size))
        #self.adavol_button=ctk.CTkLabel(self, text=None, image=self.adavol_blue_image if self.player.has_adavol else self.adavol_black_image)
        #self.adavol_button.grid(column=2, row=0,padx=(2,15))
        #self.adavol_button.bind("<Button-1>", self.toggle_adavol)

        self.output_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.output_panel.grid(row=0,column=2,padx=(0,self.default_padding))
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

        self.speaker_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"speaker.png")),size=(self.img_size//2,self.img_size//2))
        self.speaker_label = ctk.CTkLabel(self.output_panel, text = "", image = self.speaker_image)
        self.speaker_label.grid(column=4, row=0,pady=(4,2))
        self.slider = ctk.CTkSlider(self.output_panel, width=100, from_=0,to=1,orientation='horizontal',command=slider_changed)
        self.slider.grid(column=5,row=0,pady=(4,2))
        self.slider.set(0.5)
        slider_changed(0.5)

        ## Wavering Slider
        #def wavering_slider_changed(event):
            #self.player.set_wavering_amplitude(0.7*float(event))

        #self.wave_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"wave.png")),size=(self.img_size//2,self.img_size//2))
        #self.wave_label = ctk.CTkLabel(self.output_panel, text = "", image = self.wave_image)
        #self.wave_label.grid(column=4, row=1,pady=(2,4))
        #self.wavering_slider = ctk.CTkSlider(self.output_panel, width=120, from_=0,to=1,orientation='horizontal',command=wavering_slider_changed,
        #                                    button_color=ambience_colors[0],button_hover_color=ambience_colors[1])
        #self.wavering_slider.grid(column=5,row=1,pady=(2,4))
        #self.wavering_slider.set(0.5)
        #wavering_slider_changed(0.5)
        

class GUI:
    padding=12

    logo_width=160
    logo_hw_ratio=7/16
    logo_height=logo_hw_ratio*logo_width

    #max_controllers=20
    n_controller_cols=1
    
    def __init__(self, root, music_dir, autoset_tags_from_folders=False):
        root.title('Sound Layer')
        self.root=root
        self.music_dir=music_dir
        self.lp_dir=self.music_dir / "_fx"

        self.controllers=[]
        self.player=Record_Player()

        root.columnconfigure(0,weight=1, uniform="equal", minsize=200)
        root.columnconfigure(1,weight=3, uniform="equal")
        root.rowconfigure(0,weight=1, uniform="equal")

        #self.song_selector = Song_Selector(root, load_cmd=self.add_controller, music_dir=music_dir, autoset_tags_from_folders=autoset_tags_from_folders)
        self.song_selector = Song_Selector(root, load_cmd=lambda path: self.root.after_idle(lambda:self.add_controller(path)), music_dir=music_dir, fg_color=area_colors, corner_radius=10)
        self.song_selector.grid(row=0,column=0,sticky="nsew",padx=(self.padding,self.padding/2),pady=self.padding)

        self.side_frame=ctk.CTkFrame(root,fg_color="transparent")
        self.side_frame.columnconfigure(0,weight=1, uniform="equal")
        self.side_frame.rowconfigure(1,weight=6, uniform="equal")
        self.side_frame.grid(row=0,column=1,sticky="nsew",padx=(self.padding/2,self.padding),pady=self.padding)

        self.top_bar=ctk.CTkFrame(self.side_frame,fg_color="transparent")
        self.top_bar.columnconfigure(0,weight=1)
        #self.top_bar.columnconfigure(1,weight=1,uniform="equal")
        self.top_bar.rowconfigure(0,weight=1)
        self.top_bar.grid(row=0,column=0,sticky="nsew",pady=(0,self.padding/2))

        self.title_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"logo.png")),size=(self.logo_width,self.logo_height))
        self.title=ctk.CTkLabel(self.top_bar, image=self.title_image, text="",height=self.logo_height)
        #ctk.CTkLabel(self.side_frame,text="SLAYER 4.1", font=("Arial Black", 32,"bold"))
        #self.title.grid(row=0,column=0,padx=(0,35),pady=(0,10),stick="nsew")
        self.title.place(relx=0.33,rely=0.55,anchor=ctk.CENTER)
        self.side_frame.rowconfigure(0,weight=0,minsize=1.4*self.logo_height)

        self.master_controller=Master_Controller(self.top_bar,self.player, self, fg_color=area_colors, corner_radius=10)
        self.master_controller.grid(row=0,column=0,sticky="e")

        self.music_frame=ctk.CTkScrollableFrame(self.side_frame,corner_radius=10,fg_color=area_colors,border_width=0)
        self.music_frame._scrollbar.grid_configure(padx=(0, 10))
        self.music_frame._scrollbar.configure(width=15,height=0)
        # make invisible and enable later when needed
        self.music_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
        self.music_frame.columnconfigure(0,weight=1,uniform="equal")
        self.music_frame.grid(row=1,column=0,sticky="nsew",pady=(self.padding/2,0))

        self.size=(0,0)
        self.side_frame.bind("<Configure>", self.on_resize, add="+")

        root.protocol("WM_DELETE_WINDOW", self.destroy)
        root.state("zoomed")
        #self.on_resize(None)

    def on_resize(self, event):
        #if (self.root.winfo_width()==self.size[0] and self.root.winfo_height()==self.size[1]):
        #    return event

        # force the frames to update their sizes first before calculating if we need to adjust
        self.top_bar.update_idletasks()
        self.music_frame.update_idletasks() 
        self.size=(self.root.winfo_width(),self.root.winfo_height())

        # show/hide logo depending on the space available

        #  adjust for master controller switching between centered and right aligned 
        #  to correctly calculate available space
        virtual_mc_left_bound=self.top_bar.winfo_x()+self.top_bar.winfo_width()-(self.master_controller.winfo_width()+self.padding)
        title_mc_separation = virtual_mc_left_bound - (self.title.winfo_x()+self.title.winfo_width())
        occupied_width=self.master_controller.width + self.title.winfo_width() + 40
        if self.title.winfo_ismapped() and title_mc_separation<self.padding:
            self.title.place_forget()
            self.master_controller.grid_configure(sticky="")
        elif not self.title.winfo_ismapped() and title_mc_separation > self.padding:
            self.title.place(relx=0.33,rely=0.55,anchor=ctk.CENTER)
            self.master_controller.grid_configure(sticky="e")

        # force controller text update
        for c in self.controllers:
            c.fit_title()

        # adjust number of controller columns
        #if self.controllers:
        #    prev_cols=self.n_controller_cols
        #    self.n_controller_cols=max(1,int(np.floor((self.music_frame.winfo_width()-self.padding)/(self.controllers[0].winfo_reqwidth()+self.padding+10))))
            
        #    if prev_cols!=self.n_controller_cols:
        #        for i in range(max(prev_cols,self.n_controller_cols)):
        #            self.music_frame.columnconfigure(i,weight=1 if i<self.n_controller_cols else 0,uniform="equal" if i<self.n_controller_cols else "")
        #        for i,sc in enumerate(self.controllers):
        #            self.place_controller(sc,i)

    def place_controller(self,sc,slot_id):
        row=int(slot_id/self.n_controller_cols)
        col=slot_id%self.n_controller_cols

        sc.grid(row=row,column=col, 
                padx=(self.padding if col==0 else self.padding/2, self.padding if col==(self.n_controller_cols-1) else self.padding/2),
                pady=(self.padding if row==0 else self.padding/2, self.padding if row==int(slot_id/self.n_controller_cols) else self.padding/2),
                ipadx=2,
                ipady=2,
                sticky="ew"
                )
        self.music_frame.update_idletasks()

        # show/hide scroll-bar depending on list-length
        #if self.music_frame.winfo_height()>=self.music_frame._parent_canvas.winfo_height():
        #    self.music_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
        #else:
        #    self.music_frame._scrollbar.configure(button_color=self.music_frame.cget("fg_color"))

    def add_controller(self, path):
        # no slots available
        #if len(self.controllers)>=self.max_controllers:
        #    return False
        def task():
            slot_id=len(self.controllers)
            sc=Sound_Controller(self.music_frame,self,self.player,path,has_lp=True)
            self.controllers.append(sc)
            self.place_controller(sc,slot_id)
            #if len(self.controllers)==1: # call resize if this is the first controller we add
            #    self.on_resize(None)

        self.root.after(10,task())

    def remove_controller(self, obj):
        def task():
            obj_id=None
            for slot_id,sc in enumerate(self.controllers):
                # if we are past the removed object move all following controllers one slot to the front to fill the gap
                if obj_id is not None:
                    self.place_controller(sc,slot_id-1)
                if sc is obj:
                    obj_id=slot_id
            if obj_id is not None:
                self.controllers.pop(obj_id)

        self.root.after(10,task())

    def destroy(self):
        self.player.close()  
        self.root.destroy()
             

    def show_error_message(self, msg, duration=5000):
        # Create the label
        error_label = ctk.CTkLabel(self.root, text=msg, padx=20, pady=20, fg_color=ctk.ThemeManager.theme["CTkFrame"]["border_color"], text_color="white",
                                    font=("Helvetica", 16),corner_radius=10)

        # Get the window size and place the label at the bottom center
        self.root.update_idletasks()  # Make sure dimensions are updated
        window_width = self.root.winfo_width()
        window_height = self.root.winfo_height()

        label_width = error_label.winfo_reqwidth()
        label_height = error_label.winfo_reqheight()

        x = (window_width - label_width) // 2
        y = window_height - label_height - 30  # 10 pixels above the bottom

        error_label.place(x=x, y=y)

        # Automatically remove after duration (milliseconds)
        self.root.after(duration, error_label.destroy)


class FolderSelector:
    recent_folder_log="folders.log"
    outer_padding=30
    def __init__(self,root,select_cmd):
        root.title('SLayer - Folder Selection')
        self.root=root
        self.select_cmd=select_cmd

        # Set window size
        window_width = 250
        window_height = 200

        # Get screen dimensions
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        # Calculate center position
        x = int((screen_width / 2) - (window_width / 2))
        y = int((screen_height / 2) - (3*window_height / 2))

        # Set the geometry of the window
        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")

        """
        self.recent_folders=[]
        if not os.path.exists(self.recent_folder_log):
            with open(self.recent_folder_log,"w") as f:
                pass
        else:
            with open(self.recent_folder_log,"r") as f:
                self.recent_folders=f.readlines()
        """
        self.frame = ctk.CTkFrame(root,fg_color="transparent")
        self.frame.pack(expand=True)

        self.pretitle=ctk.CTkLabel(self.frame,text="Welcome to", font=("Arial", 14))
        self.title=ctk.CTkLabel(self.frame,text="SOUND LAYER", font=("Arial Black", 16,"bold"))
        self.folder_text = ctk.CTkLabel(self.frame, text="Select a folder\nwith mp3-files to load")
        self.folder_button = ctk.CTkButton(self.frame, text="Open Folder", command=self.select_folder)
        self.pretitle.pack(padx=self.outer_padding,pady=(self.outer_padding,0))
        self.title.pack(padx=self.outer_padding,pady=(0,5))
        self.folder_text.pack(padx=self.outer_padding,pady=(5,5))
        self.folder_button.pack(padx=self.outer_padding,pady=(5,self.outer_padding))

        """
        if False and self.recent_folders:
            self.recent_folders_frame=ctk.CTkFrame(root)
            for el in self.recent_folders:
                btn=ctk.CTkButton(self.recent_folders_frame,text=el,command=lambda:self.set_selected_folder(el))
                btn.pack(padx=5,pady=5)
            self.recent_folders_frame.pack(padx=5,pady=(5,10))
        """

        # add icon for cases that are not a macos app-bundle
        if not getattr(sys, "frozen", False) or sys.platform == "win32":
            window_icon = ImageTk.PhotoImage(Image.open(os.path.join(resource_folder,"icon.png")))
            self.root.iconphoto(False, window_icon)

        # show on top of other windows
        self.root.lift()
        self.root.focus_force()

        self.selected_folder=None

        # load one mp3 here to initialize all libraries in the background 
        # (suspected cause of crashes at startup)
        init_helper_song = Song(os.path.join(resource_folder,"init_helper.mp3"))

        # deubug shortcut
        #self.root.after(100,lambda: self.frame.destroy() or self.root.after_idle(lambda: self.select_cmd(pl.Path("../music/"))))
        root.mainloop()
    """
    def set_selected_folder(self,folder):
        self.selected_folder=folder
        self.root.destroy()
    """

    def select_folder(self):
        folder_path=tk.filedialog.askdirectory(parent=self.root,initialdir=os.getcwd())
        if not folder_path:
            return None
        
        folder_path = pl.Path(folder_path)

        """
        # remember selected folder
        if folder_path in self.recent_folders:
            self.recent_folders.pop(folder_path)
        self.recent_folders.insert(0,folder_path)
        with open(self.recent_folder_log,"w") as f: # only ever remember last five
            for el in self.recent_folders[:5]:
                f.write(el+"\n")
        """
        #self.selected_folder=folder_path
        self.frame.destroy()
        self.root.after_idle(lambda: self.select_cmd(folder_path))
        #self.root.destroy()

if __name__=="__main__":
    root = ctk.CTk()
    FolderSelector(root, select_cmd=lambda folder_path: GUI(root,music_dir=folder_path,autoset_tags_from_folders=False))
    #music_dir=FolderSelector(root).selected_folder
    #GUI(root,music_dir=music_dir,autoset_tags_from_folders=False)
    os._exit(0)
