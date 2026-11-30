## TODO
#   - Output-Device Combobox with automatic fetching on click
#   - Music/Ambience Separation
#   - Player drag'n'drop
#  (- C++ port (fmod, qt, qtquick/qml))
# lost features from v2: max_minutes clipping, random starting point, yt-dlp integration


import os,sys,random,time
# required call to enable --one-dir pyinstaller packaging on Windows
if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
import argparse
import numpy as np
imprt threading as thr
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

class Sound_Controller():
    img_size=40
    small_img_size=40//1.7

    hw_ratio=1/2.8
    default_width=240
    scale=1
    fontsize=15
    use_wavering_amplitude=0.55
    custom_title_set=False

    width=int(default_width * scale)
    height=int(default_width*hw_ratio * scale)

    def __init__(self, root, gui, player, song_path, has_lp=True, is_ambience=False, *args, **kwargs):
        self.gui=gui
        self.player=player
        self.song_path=song_path
        self.has_lp=has_lp
        self.is_ambience=is_ambience

        self.disc=None
        self.busy=True
        self.title=song_path.stem
        self.display_title=self.title

        self.is_playlist=self.song_path.is_dir()

        self._dragging=False
        self.draggable_elements=None

        self.frame=None
        self.build_args=args
        self.build_kwargs=kwargs
        self.build_ui(root,*args,**kwargs)

        # load song
        self.kill_flag = thr.Event()
        self.loading_thread = thr.Thread(target=self.load_song,args=(self.song_path,))
        self.loading_thread.start()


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

        # old code from using the typeswitch-button!
        #next_frame_idx=(self.gui.controller_frames.index(self.root) + 1)%len(self.gui.controller_frames)
        #next_frame=self.gui.controller_frames[next_frame_idx]
        #self.gui.put_controller(self,next_frame)

        self.refresh_ui()
   
    def refresh_ui(self):
        # set icon-set depending on the sound-type
        if self.is_ambience:
            self.play_image = self.play_image_black
            self.pause_image = self.pause_image_green
            self.fx_image = self.fx_image_green
            self.slider.configure(button_color=ambience_colors[0],
                                  button_hover_color=ambience_colors[1],
                                  progress_color=ambience_colors)
        else:
            self.play_image = self.play_image_black
            self.pause_image = self.pause_image_blue
            self.fx_image = self.fx_image_blue
            self.slider.configure(button_color=music_colors[0],
                                  button_hover_color=music_colors[1],
                                  progress_color=music_colors)

        # update icons and button-state to match the current player settings
        if not self.busy and self.disc is not None: # set activated UI
            # play-button
            if interpret_state(self.disc)["main"] in ("pausing","paused"):
                self.play_button.configure(image=self.play_image)
            else:
                self.play_button.configure(image=self.pause_image)
            # fx-button
            if self.disc.has_lp and interpret_state(self.disc)["lp"] not in ("inactive","deactivating"):
                self.fx_button.configure(image=self.fx_image)
            else:
                self.fx_button.configure(image=self.noFx_image)
            # remove-button
            self.remove_button.configure(image=self.remove_image)
            # slider
            self.slider.configure(state="normal")
            self.slider.set(self.disc.volume/2)
            # playlist-controls
            if self.is_playlist:
                self.forward_button.configure(image=self.forward_image_black)
                self.backward_button.configure(image=self.backward_image_black)
        else: # set deactivated UI
            if self.is_playlist:
                self.forward_button.configure(image=self.forward_image_grey)
                self.backward_button.configure(image=self.backward_image_grey)
            self.play_button.configure(image=self.play_disabled_image)
            self.fx_button.configure(image=self.fx_disabled_image)
            self.remove_button.configure(image=self.remove_disabled_image)
            self.slider.configure(state="disabled")

    def set_title(self,title):
        self.title=title
        self.frame.after(0,lambda:self.fit_title())

    def fit_title(self):
        display_title=self.title
        title_width=self.title_font.measure(display_title)

        available_width = self.sound_title_frame.winfo_width()-2*5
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
        self.display_title=display_title

    # will use the last supplied args and kwargs if none are specified
    def build_ui(self, root, *args, **kwargs):
        if self.frame is not None:
            self.frame.destroy()

        self.root=root
        if len(args)!=0:
            self.build_args=args
        if len(kwargs)!=0:
            self.build_kwargs=kwargs
        self.frame = ctk.CTkFrame(self.root,*self.build_args,**self.build_kwargs)

        #self.grid_propagate(False)
        #self.pack_propagate(False)
        self.frame.rowconfigure(0,weight=0)
        self.frame.rowconfigure(1,weight=1)
        self.frame.columnconfigure(0,weight=0)
        self.frame.columnconfigure(1,weight=0)
        self.frame.columnconfigure(2,weight=1)
        self.frame.columnconfigure(3,weight=0)

        ## Create Elements

        self.upper_frame=ctk.CTkFrame(self.frame,fg_color="transparent")

        # Song Title
        self.title_font=ctk.CTkFont(family="Arial", size=self.fontsize)
        self.sound_title_frame=ctk.CTkFrame(self.upper_frame,fg_color="transparent")
        self.sound_title=ctk.CTkLabel(self.sound_title_frame,pady=1,text=self.display_title,font=self.title_font,height=self.title_font.metrics('linespace'))

        # Playlist Control
        if self.is_playlist:
            self.forward_image_black  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_black.png")),size=(self.small_img_size,self.small_img_size))
            self.forward_image_grey   = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_grey.png")),size=(self.small_img_size,self.small_img_size))
            self.backward_image_black  = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_black.png")).rotate(180),size=(self.small_img_size,self.small_img_size))
            self.backward_image_grey   = ctk.CTkImage(Image.open(os.path.join(resource_folder,"forward_grey.png")).rotate(180),size=(self.small_img_size,self.small_img_size))
            
            self.forward_button_frame=ctk.CTkFrame(self.upper_frame,fg_color="transparent")
            self.backward_button_frame=ctk.CTkFrame(self.upper_frame,fg_color="transparent")

            self.forward_button=ctk.CTkLabel(self.forward_button_frame, text=None, image=self.forward_image_grey,height=0)
            self.backward_button=ctk.CTkLabel(self.backward_button_frame, text=None, image=self.backward_image_grey,height=0)
            self.forward_button.bind("<Button-1>", lambda event: self.disc and self.disc.skip_forward())
            self.backward_button.bind("<Button-1>", lambda event: self.disc and self.disc.skip_backward())
                
        # Remove Button
        def remove_slot(event):
            if not self.busy and self.disc is not None:
                self.destroy()
        self.remove_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"quit.png")),size=(self.img_size,self.img_size))
        self.remove_disabled_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"quit_grey.png")),size=(self.img_size,self.img_size))
        self.remove_button=ctk.CTkLabel(self.frame, text=None, image=self.remove_disabled_image,padx=0,pady=0)
        self.remove_button.configure(image=self.remove_image)
        self.remove_button.bind("<Button-1>", remove_slot)
        
        # Volume Slider
        def slider_changed(event):
            if not self.busy and not self.disc is None:
                self.disc.volume=2*float(event) # make slider range from 0 to 2 (so that middle is default)
        self.slider = ctk.CTkSlider(self.frame,from_=0,to=1,orientation='horizontal',progress_color=ambience_colors if self.is_ambience else music_colors,command=slider_changed)

        # FX Button
        if self.has_lp:
            self.fx_image_blue =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_blue.png")),size=(self.img_size,self.img_size))
            self.fx_image_green =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_green.png")),size=(self.img_size,self.img_size))
            self.noFx_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_black.png")),size=(self.img_size,self.img_size))
            self.fx_disabled_image =ctk.CTkImage(Image.open(os.path.join(resource_folder,"fx_grey.png")),size=(self.img_size,self.img_size))
            self.fx_button=ctk.CTkLabel(self.frame, text=None, image=self.fx_disabled_image,padx=0,pady=0)
            self.fx_button.configure(image=self.noFx_image)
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
        self.play_button=ctk.CTkLabel(self.frame, text=None, image=self.play_image_black,padx=0,pady=0)
        self.play_button.bind("<Button-1>", self.toggle)

        # Type Label/Switch
        #self.type_switch=ctk.CTkLabel(self.sound_title_frame, text="Ambience" if self.is_ambience else "Music",
        #                                fg_color="transparent",
        #                                text_color=ambience_colors[0] if self.is_ambience else music_colors[0],
        #                                font=("Arial",self.fontsize//1.1),height=0)
        #self.type_switch.bind("<Button-1>", command=self.toggle_type)
        #self.type_switch.bind("<Leave>", lambda e: self.type_switch.configure(text_color=ambience_colors[0] if self.is_ambience else music_colors[0]))
        #self.type_switch.bind("<Enter>", lambda e: self.type_switch.configure(text_color=ambience_colors[1] if self.is_ambience else music_colors[1]))
        

        ## Place Elements

        self.upper_frame.grid(column=0,row=0,columnspan=4,pady=(10,0),padx=(10,10),sticky="we")
        if self.is_playlist:
            self.backward_button.pack(side=tk.TOP,anchor="n")
            self.forward_button.pack(side=tk.TOP,anchor="n")

            self.backward_button_frame.pack(side=tk.LEFT,fill="y")
            self.forward_button_frame.pack(side=tk.RIGHT,fill="y")
            self.sound_title_frame.pack(side=tk.RIGHT,expand=True,fill="x")
            
        else:
            self.sound_title_frame.pack(side=tk.LEFT,expand=True,fill="x")
        self.sound_title.pack(side=tk.TOP,padx=5,pady=(2,0),expand=True)
        #self.type_switch.pack(side=tk.TOP,pady=(3,0),fill="x")

        self.play_button.grid(column=0, row=1,padx=(10,3),pady=(0,5))
        if self.has_lp:
            self.fx_button.grid(column=1, row=1,padx=0,pady=(0,5))

        self.slider.grid(column=2,row=1,padx=0,pady=(0,5),sticky="we")
        self.remove_button.grid(column=3, row=1,padx=(0,10),pady=(0,5))
                         
        self.refresh_ui()
        
        # Elements that when clicked on can start a dragging event
        self.draggable_elements=[self.frame,self.upper_frame,self.sound_title_frame,self.sound_title]
        for el in self.draggable_elements:
            el.bind("<ButtonPress-1>", self._on_drag_start)

        self.root.after(0,lambda: self.fit_title())

    def _on_drag_start(self, event):
        # failsafe if something went wrong and the previous drag wasnt properly ended
        if self._dragging and self.drag_placeholder is not None:
            self.gui.remove_controller(self.drag_placeholder)
            self.drag_placeholder.destroy()

        self._dragging = True
        self.original_frame = self.root
        self._drag_offset_x = self.frame.winfo_rootx()-event.x_root-self.gui.root.winfo_rootx()
        self._drag_offset_y = self.frame.winfo_rooty()-event.y_root-self.gui.root.winfo_rooty()
        prev_dims=(self.frame.winfo_width(),self.frame.winfo_height())
        self.original_idx=self.gui.remove_controller(self)
        self.drag_placeholder = Placeholder_Controller(self.root,border_width=2,width=prev_dims[0],height=prev_dims[1]-10)
        self.gui.put_controller(self.drag_placeholder,self.root,idx=self.original_idx)

        def replace():
            self.frame.grid_forget()
            self.build_ui(self.gui.root)
            # Bind to the global window so motions are detected anywhere in the window, 
            # even if the cursor shortly leaves the element
            self.gui.root.bind("<Motion>", self._on_drag_motion)
            self.gui.root.bind("<ButtonRelease-1>", self._on_drag_end)
            self.gui.root.bind("<Escape>",self._on_drag_end)
            self.frame.grid_propagate(False)
            self.frame.configure(width=prev_dims[0],height=prev_dims[1])
            self.frame.place(x=event.x_root+self._drag_offset_x,y=event.y_root+self._drag_offset_y)
            self.frame.lift()
            
            #self.frame.bind("<ButtonRelease-1>", self._on_drag_end)
        self.root.after_idle(lambda: replace())

    def _on_drag_motion(self, event):
        if not self._dragging:
            return

        x = event.x_root + self._drag_offset_x
        y = event.y_root + self._drag_offset_y

        self.frame.place(x=x,y=y)

        placement_frame,placement_idx = self.get_placement(event.x_root,event.y_root)
        if placement_frame is None:
            return
        self.gui.put_controller(self.drag_placeholder,placement_frame,placement_idx)

    def _on_drag_end(self, event):
        if not self._dragging:
            return
        self.gui.root.unbind("<Motion>")
        self.gui.root.unbind("<ButtonRelease-1>")
        self.gui.root.unbind("<Escape>")
        self._dragging = False
        # reuse position indicated by the placeholder instead of querying again
        placement_frame=self.drag_placeholder.root
        placement_idx=self.gui.remove_controller(self.drag_placeholder)
        self.drag_placeholder.destroy()

        if placement_frame is None:
            # put back into old frame if we didn't drag into a valid place
            self.gui.put_controller(self,self.original_frame,self.original_idx)
            return

        self.gui.put_controller(self,placement_frame,placement_idx)

    # returns a placable frame and placement-idx if the given position is hovering over a valid spot
    def get_placement(self, x, y):
        for i,frame in enumerate(self.gui.controller_frames):
            frame_corner=(frame.winfo_rootx(),frame.winfo_rooty())
            frame_extent=self.gui.side_frame.grid_bbox(i,2)[2:]

            x_diff=x-frame_corner[0]
            y_diff=y-frame_corner[1]

            if 0<x_diff<frame_extent[0] and 0<y_diff<frame_extent[1]:
                col=int(x_diff//(frame_extent[0]/self.gui.n_cols[frame]))
                row=y_diff//(self.height+self.gui.padding)
                if len(self.gui.controllers[frame])==0:
                    placement_idx=0
                else:
                    placement_idx=min(len(self.gui.controllers[frame])-1,row*self.gui.n_cols[frame]+col)
                return frame, placement_idx

        return None,None

    # make placable like a regular frame
    def grid(self, *args, **kwargs):
        self.frame.grid(*args,**kwargs)

    def place(self, *args, **kwargs):
        self.frame.place(*args,**kwargs)

    def pack(self, *args, **kwargs):
        self.frame.pack(*args,**kwargs)

    def destroy(self):
        self.kill_flag.set()
        if self.disc is not None:
            self.player.remove(self.disc)
        self.gui.remove_controller(self)
        self.frame.destroy()

    def load_song(self, path):
        # deactivate UI
        self.busy=True
        self.refresh_ui()

        message=" (Loading...)"
        self.set_title(self.title+message)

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
                # create Songs step-wise so we can listen for stop-even in between 
                # (critical bc. Song-init. also handles creation of lp-Version that should not be interrupted)
                songs=[]
                for path in paths:
                    songs.append(Song(path,has_lp=self.has_lp,blocking_load=True,lp_dir=self.gui.lp_dir))
                    if self.kill_flag.is_set():
                        return

                self.disc=Record_Disc(
                            songs=songs,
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
        self.disc.volume=1.0
        self.disc.wavering_amplitude=self.use_wavering_amplitude if self.is_ambience else 0.0

        self.busy=False
        self.refresh_ui()
        self.set_title(self.title.replace(message,""))
 
class Placeholder_Controller():
    def __init__(self,root,*args,**kwargs):
        self.is_ambience=None
        self.build_args=args
        self.build_kwargs=kwargs
        self.build_ui(root,*args,**kwargs)
    # make placable like a regular frame
    def grid(self, *args, **kwargs):
        self.frame.grid(*args,**kwargs)
    def place(self, *args, **kwargs):
        self.frame.place(*args,**kwargs)
    def pack(self, *args, **kwargs):
        self.frame.pack(*args,**kwargs)
    def build_ui(self,root,*args,**kwargs):
        self.root=root
        if len(args)!=0:
            self.build_args=args
        if len(kwargs)!=0:
            self.build_kwargs=kwargs
        self.frame = ctk.CTkFrame(self.root,*self.build_args,**self.build_kwargs)
        return
    # these can be called while still in the dragging event so they require a pass-implementation
    def toggle_type(self):
        return
    def fit_title(self):
        return

    def destroy(self):
        self.frame.destroy()


class Master_Controller(ctk.CTkFrame):
    img_size=50
    hw_ratio=1/3.2
    default_width=300
    scale=1
    default_padding=15

    width=default_width * scale
    height=default_width*hw_ratio * scale

    ## Play Button
    def pause_play(self,event):
        for controller_frame in self.GUI.controllers.keys():
            for slot in self.GUI.controllers[controller_frame]:
                if interpret_state(slot.disc)["main"] in ("playing","starting"):
                    slot.toggle()
            
    ## FX Button
    def toggle_lp(self,event):
        for slot in self.GUI.controllers[self.GUI.ambience_frame]:
            if slot.is_ambience and slot.disc is not None:
                slot.toggle_lp()

    def disable_lp(self,event):
        for slot in self.GUI.controllers[self.GUI.ambience_frame]:
            if interpret_state(slot.disc)["lp"] in ("active", "activating"):
                slot.toggle_lp()

    def enable_lp(self,event):
        for slot in self.GUI.controllers[self.GUI.ambience_frame]:
            if interpret_state(slot.disc)["lp"] in ("inactive","deactivating"):
                slot.toggle_lp()



    def __init__(self, root, player, GUI,*args,**kwargs):
        super().__init__(root,*args,**kwargs, width=self.width, height=self.height)
        self.grid_propagate(False)
        self.player=player
        self.GUI=GUI

        self.rowconfigure(0,weight=1)
        self.columnconfigure((0,1,2,3),weight=1)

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
        self.output_panel.grid(row=0,column=2,padx=(self.default_padding//2,self.default_padding),pady=(0,3))
        self.output_panel.rowconfigure((0,1),weight=1)
        self.output_panel.columnconfigure((0,1),weight=1)

        ## Volume Slider
        def slider_changed(event):
            self.player.master_vol=float(event)

        self.speaker_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"speaker.png")),size=(self.img_size//2,self.img_size//2))
        self.speaker_label = ctk.CTkLabel(self.output_panel, text = "", image = self.speaker_image)
        self.speaker_label.grid(column=0, row=0)
        self.slider = ctk.CTkSlider(self.output_panel, width=100, from_=0,to=1,orientation='horizontal',command=slider_changed)
        self.slider.grid(column=1,row=0)
        self.slider.set(1.0)
        slider_changed(1.0)

        ## Output Device Selector
        def device_selected(new_device):
            if new_device in self.device_dict.keys():
                new_device_idx=self.device_dict[new_device]
            else:
                new_device_idx=None
            self.player.reinint_stream(audio_device_idx=new_device_idx)
        def update_device_list():
            # update device list
            self.device_dict=player.get_available_devices()
            self.device_selector.configure(values=list(self.device_dict.keys()))

        self.device_selector=ctk.CTkComboBox(self.output_panel,values=[],command=device_selected,justify='center',state="readonly")
        # override open-dropdown function to hook in the updater thread
        self.org_fct=self.device_selector._open_dropdown_menu
        self.device_selector._open_dropdown_menu=lambda *args,**kwargs: (thr.Thread(target=lambda: update_device_list(),daemon=True).start(), self.org_fct(*args,**kwargs))
        self.device_dict={}
        self.device_selector.set("Default Device")
        self.device_selector.grid(column=0,row=1,columnspan=2,pady=(4,0))
        thr.Thread(target=lambda: update_device_list(),daemon=True).start()

class GUI:
    padding=15

    logo_width=160
    logo_hw_ratio=7/16
    logo_height=logo_hw_ratio*logo_width
    
    def __init__(self, root, music_dir, autoset_tags_from_folders=False):
        root.title('Sound Layer')
        self.root=root
        self.music_dir=music_dir
        self.lp_dir=self.music_dir / "_fx"

        self.player=Record_Player()

        root.columnconfigure(0,weight=1, uniform="equal", minsize=200)
        root.columnconfigure(1,weight=3, uniform="equal")
        root.rowconfigure(0,weight=1, uniform="equal")

        self.song_selector = Song_Selector(root, load_cmd=lambda path: 
                                                    self.root.after_idle(lambda: self.put_controller(Sound_Controller(self.controller_frames[0],self,self.player,path,has_lp=True),self.controller_frames[0])), 
                                           music_dir=music_dir, fg_color=area_colors, corner_radius=10)
        self.song_selector.grid(row=0,column=0,sticky="nsew",padx=(self.padding,self.padding/2),pady=self.padding)

        self.side_frame=ctk.CTkFrame(root,fg_color="transparent")
        self.side_frame.columnconfigure(0,weight=1, uniform="equal")
        self.side_frame.rowconfigure(1,weight=6, uniform="equal")
        self.side_frame.grid(row=0,column=1,sticky="nsew",padx=(self.padding/2,self.padding),pady=self.padding)

        self.top_bar=ctk.CTkFrame(self.side_frame,fg_color="transparent")
        self.top_bar.columnconfigure(0,weight=1)
        #self.top_bar.columnconfigure(1,weight=1,uniform="equal")
        self.top_bar.rowconfigure(0,weight=1)
        self.top_bar.grid(row=0,column=0,columnspan=2,sticky="nsew",pady=(0,self.padding/2))

        self.title_image=ctk.CTkImage(Image.open(os.path.join(resource_folder,"logo.png")),size=(self.logo_width,self.logo_height))
        self.title=ctk.CTkLabel(self.top_bar, image=self.title_image, text="",height=self.logo_height)
        #ctk.CTkLabel(self.side_frame,text="SLAYER 4.1", font=("Arial Black", 32,"bold"))
        #self.title.grid(row=0,column=0,padx=(0,35),pady=(0,10),stick="nsew")
        self.title.place(relx=0.33,rely=0.55,anchor=ctk.CENTER)
        self.side_frame.rowconfigure(0,weight=0,minsize=1.4*self.logo_height)
        self.side_frame.rowconfigure(1,weight=0)
        self.side_frame.rowconfigure(2,weight=1)
        

        self.master_controller=Master_Controller(self.top_bar,self.player, self, fg_color=area_colors, corner_radius=10)
        self.master_controller.grid(row=0,column=0,sticky="e")

        self.controller_frames=[]
        self.n_cols={}
        controller_frame_titles=["MUSIC","AMBIENCE"]
        self.side_frame.columnconfigure(0,weight=1)
        self.side_frame.columnconfigure(1,weight=0,minsize=1.2*Sound_Controller.default_width+2*self.padding)
        for i in range(2):
            fr=ctk.CTkScrollableFrame(self.side_frame,corner_radius=10,fg_color=area_colors,border_width=0)
            fr._scrollbar.grid_configure(padx=self.padding/3,pady=1.5*self.padding)
            # make invisible and enable later when needed
            fr._scrollbar.configure(button_hover_color=area_colors[1],button_color=area_colors[1],width=15)
            fr.columnconfigure(0,weight=1,uniform="equal")
            fr.grid(row=2,column=i,sticky="nsew",pady=(self.padding/2,0),padx=(0,self.padding/2))
            self.controller_frames.append(fr)
            self.n_cols.update({fr:1})
        
            fr_title = ctk.CTkLabel(self.side_frame,text=controller_frame_titles[i],font=("Helvetica",20),text_color=fr.cget("border_color"))
            fr_title.grid(row=1,column=i,sticky="nw",padx=1.5*self.padding,pady=(self.padding/2,0)) # use large columnspan to always center even when col-num changes

        # store controllers in dict for corresponding frame they are currently in
        self.controllers={f:[] for f in self.controller_frames}
        self.music_frame,self.ambience_frame=self.controller_frames # short-hand notation

        self.size=(0,0)
        self.side_frame.bind("<Configure>", self.on_resize, add="+")

        root.protocol("WM_DELETE_WINDOW", self.destroy)
        root.state("zoomed")
        self.on_resize(None)

    def on_resize(self, event):
        #if (self.root.winfo_width()==self.size[0] and self.root.winfo_height()==self.size[1]):
        #    return event

        # force the frames to update their sizes first before calculating if we need to adjust
        self.top_bar.update_idletasks()
        for fr in self.controller_frames:
            fr.update_idletasks() 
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

        # adjust number of music columns dynamically
        prev_cols=self.n_cols[self.music_frame]
        self.n_cols[self.music_frame]=max(1,int(np.floor((self.music_frame.winfo_width()-self.padding)/(Sound_Controller.default_width+self.padding+10))))
        if prev_cols!=self.n_cols[self.music_frame]:
            for i in range(max(prev_cols,self.n_cols[self.music_frame])):
                self.music_frame.columnconfigure(i,weight=1 if i<self.n_cols[self.music_frame] else 0,uniform="equal" if i<self.n_cols[self.music_frame] else "empty")
            for sc in self.controllers[self.music_frame]: # re-position all controllers in the music frame
                self.update_controller_location(sc)
        # refit title also when no cols were changed
        for sc in self.controllers[self.music_frame]:
            sc.fit_title()

    # put a controller in the given frame while keeping the internal bookkeeping intact
    # (ensures controller uniqueness, so putting a controller already tracked 
    #  by the internal lists will simply move it and not create a copy!)
    def put_controller(self, sc, frame, idx=-1):
        if not frame in self.controllers:
            return
        # is this controller assigned to a different frame and placed in that corresponding list? -> remove it first
        if idx==-1: # put at end
            idx=len(self.controllers[frame])
        if len(self.controllers[frame]) <= idx or self.controllers[frame][idx]!=sc:
            self.remove_controller(sc) # ensure uniqueness (will pass if sc is not placed anywhere)
            self.controllers[frame].insert(idx,sc)
            for sc_i in self.controllers[frame][idx:]:
                self.update_controller_location(sc_i)
        
        # enfore correct type for corresponding column-category
        if (frame==self.music_frame and sc.is_ambience) or (frame==self.ambience_frame and not sc.is_ambience):
            sc.toggle_type()

    def remove_controller(self, sc):        
        # can only remove a controller that is placed in one of our frames
        if not (sc.root in self.controllers and sc in self.controllers[sc.root]):
            return
        sc.frame.grid_forget()

        # remove from internal bookkeeping
        controller_column=self.controllers[sc.root]
        pop_idx=controller_column.index(sc)
        controller_column.pop(pop_idx)

        for other_sc in controller_column[pop_idx:]:
            self.update_controller_location(other_sc)

        return pop_idx

    def destroy(self):
        self.root.destroy()
        self.player.destroy()  
             
    # update a controllers location according to its position in the internal list
    def update_controller_location(self,sc):
        frame=None
        controller_column=None
        # Find the controller in the internal lists
        # search in the current UI-assigned column first
        if sc.root in self.controllers and sc in self.controllers[sc.root]:
            frame=sc.root
            controller_column=self.controllers[sc.root]
        # search other columns
        for f,ccol in self.controllers.items():
            if f!=sc.root and sc in ccol:
                frame=f
                controller_column=ccol
        # pass if controller is not found in any internal list
        if frame is None or controller_column is None:
            return

        # remove and move the controller if it is currently assigned to a dfferent frame
        if sc.root!=frame:
            self.remove_controller(sc)
            sc.build_ui(frame)

        slot_id=self.controllers[frame].index(sc)
        c_cols=self.n_cols[frame]

        row=int(slot_id/c_cols) # zero-row reserved for title
        col=slot_id%c_cols
        sc.grid(row=row,column=col, 
                padx=(self.padding, 0 if col==(c_cols-1) else self.padding), # last columns padding is occupied by scroll-bar
                pady=self.padding,
                ipadx=5,
                ipady=5,
                sticky="we"
                )

        frame.update_idletasks()
        # show/hide scroll-bar depending on list-length
        if frame.winfo_height()>=frame._parent_canvas.winfo_height():
            frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"],button_hover_color=ctk.ThemeManager.theme["CTkFrame"]["border_color"])
        else:
            frame._scrollbar.configure(button_color=frame.cget("fg_color"),button_hover_color=frame.cget("fg_color"))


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
    def __init__(self,root,select_cmd,skip_and_use_path=None):
        root.title('SLayer - Folder Selection')
        self.root=root
        self.select_cmd=select_cmd

        # load one mp3 here to initialize all libraries in the background 
        # (suspected cause of crashes at startup)
        init_helper_song = Song(os.path.join(resource_folder,"init_helper.mp3"))

        # set window icon
        window_icon = ImageTk.PhotoImage(Image.open(os.path.join(resource_folder,"icon.png")))
        self.root.iconphoto(False, window_icon)

        # if given, immediately laod given path without file-selection dialogue
        if skip_and_use_path is not None:
            self.root.after_idle(lambda: self.select_cmd(skip_and_use_path))
            self.root.mainloop()
            return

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

        # show on top of other windows
        self.root.lift()
        self.root.focus_force()

        self.selected_folder=None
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
    # shortcircuit variant where the path is passed via the cmd-line
    parser = argparse.ArgumentParser()
    parser.add_argument('--path', default=None)
    args = parser.parse_args()
    path = pl.Path(args.path) if args.path is not None else None

    root = ctk.CTk()
    FolderSelector(root, select_cmd=lambda folder_path: GUI(root,music_dir=folder_path,autoset_tags_from_folders=False),skip_and_use_path=path)
    #music_dir=FolderSelector(root).selected_folder
    #GUI(root,music_dir=music_dir,autoset_tags_from_folders=False)
    os._exit(0)
