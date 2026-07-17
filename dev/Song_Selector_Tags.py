import os
import numpy as np
from PIL import Image, ImageTk
import customtkinter as ctk

import pathlib as pl
import yaml

def get_mp3s_in_dir(path, return_subdirs=False):
    path=pl.Path(path)
    entries=[]

    for p in path.iterdir():
        if p.suffix==".mp3":
            entries.append(p)
        elif p.is_dir() and p.name[0]!="_":
            entries+=get_mp3s_in_dir(p,return_subdirs=return_subdirs)
    if len(entries)>0 and return_subdirs:
        entries.append(path)
    return entries

def change_brightness(hex_color, brightness_offset):
    rgb = [int(hex_color[i:i+2], 16) + brightness_offset for i in (1, 3, 5)]
    rgb = [min(255, max(0, value)) for value in rgb]  # Ensure values are between 0 and 255
    return '#' + ''.join(f'{value:02x}' for value in rgb)


class SongEntry(ctk.CTkFrame):
    img_size=30

    def _set_td(self,*args,**kwargs):
        if self.song_selector._td is not None:
            self.song_selector._td.destroy()
        self.song_selector._td=TagDropdown(*args,**kwargs)
    def __init__(self, 
                 song_selector, 
                 song_name,
                 tags,
                 load_cmd,
                 fg_color="transparent",
                 # make this a bit lighter to make it stand out from button-hover effects
                 hover_color=[change_brightness(el,-10) for el in ctk.ThemeManager.theme["CTkButton"]["hover_color"]], 
                 active_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"],
                 corner_radius=10,
                 **kwargs):
        super().__init__(song_selector.song_list_frame, fg_color=fg_color, corner_radius=corner_radius, **kwargs)

        self.song_selector = song_selector
        self.default_color = fg_color
        self.hover_color = hover_color
        self.active_color = active_color
        self.tags=tags

        self.song_name=song_name
        self.title_label=ctk.CTkLabel(self, text=song_name)
        self.title_label.pack(side=ctk.LEFT,padx=10,pady=5)

        self.tags_label=ctk.CTkLabel(self, text="", font=ctk.CTkFont(slant="italic"),text_color=ctk.ThemeManager.theme["CTkButton"]["text_color_disabled"])
        self.tags_label.pack(side=ctk.RIGHT,padx=10,pady=5)

        #self.load_img =ctk.CTkImage(Image.open("../icons/play_blue.png"),size=(self.img_size,self.img_size))
        #self.load_button=ctk.CTkLabel(self, text=None, image=self.load_img)
        self.load_button = ctk.CTkButton(self, command=lambda: load_cmd(song_selector.song_name_to_info[song_name]["path"]), text="Load",width=50,corner_radius=200)

        self.add_tag_button = ctk.CTkButton(self, text="Add Tag", width=0,corner_radius=200)

        self.rmv_tag_button = ctk.CTkButton(self, text="Remove Tag", width=0,corner_radius=200)

        self.set_tags(tags)

        self.active_elements=(self,self.title_label,self.tags_label,self.load_button, self.add_tag_button, self.rmv_tag_button)
        for el in self.active_elements:
            el.bind("<Enter>", self.hover)
            el.bind("<Leave>", self.unhover)
            #el.bind("<ButtonPress-1>", self.on_enter)
            #el.bind("<ButtonRelease-1>", self.on_enter)

        self.entered=False

    def set_tags(self,tags):
        self.tags=tags
        if not tags:
            self.tags_label.configure(text="")
        else:
            self.tags_label.configure(text="("+", ".join(sorted(list(tags)))+")")
        self.add_tag_button.configure(command= lambda : self._set_td(
                                                        song_selector=self.song_selector,
                                                        song_entry = self,
                                                        options = self.song_selector.gather_available_tags() - tags,
                                                        anchor_obj=self.add_tag_button,
                                                        sel_cmd=lambda val: self.song_selector.add_tag(self.song_name,val),
                                                        custom_entry=True))
        self.rmv_tag_button.configure(command= lambda : self._set_td(
                                                        song_selector=self.song_selector,
                                                        song_entry = self,
                                                        options = tags,
                                                        anchor_obj=self.rmv_tag_button,
                                                        sel_cmd=lambda val: self.song_selector.remove_tag(self.song_name,val),
                                                        custom_entry=False))

    def hover(self, event=None):
        # disable hover-updates while a dropdown is open
        if self.song_selector._td is None and (event is None or (not self.entered and str(self) in str(self.winfo_containing(event.x_root, event.y_root)))):
            def task():
                self.entered=True
                self.configure(fg_color=self.hover_color)
                self.tags_label.pack_forget()

                # Calculate available space for the label
                total_width = self.winfo_width()
                title_width=self.title_label.winfo_reqwidth()
                used_width = sum(el.winfo_reqwidth() + 4 for el in [self.load_button, self.add_tag_button, self.rmv_tag_button])
                available_width = max(total_width - used_width - 20, 0)  # 20 = label padding + safety buffer

                if title_width>available_width:
                    crop_factor=available_width/title_width
                    end_idx=max(0,int(len(self.song_name)*crop_factor)-3)
                    self.title_label.configure(text=self.song_name[:end_idx]+"...")

                if self.tags:
                    self.rmv_tag_button.pack(side=ctk.RIGHT,padx=(2,4))
                self.add_tag_button.pack(side=ctk.RIGHT,padx=2)
                self.load_button.pack(side=ctk.RIGHT,padx=(0,2))

                self.song_selector.after(10,self.song_selector.update_idletasks())
            self.song_selector.after(10,task())
            

    def unhover(self, event=None):
        # disable hover-updates while a dropdown is open
        if self.song_selector._td is None and (event is None or not str(self) in str(self.winfo_containing(event.x_root, event.y_root))):
            def task():
                self.entered=False
                self.configure(fg_color=self.default_color)
                self.load_button.pack_forget()
                self.add_tag_button.pack_forget()
                self.rmv_tag_button.pack_forget()
                self.title_label.configure(text=self.song_name)
                self.tags_label.pack(side=ctk.RIGHT,padx=10)
                self.song_selector.after(10,self.song_selector.update_idletasks())
            self.song_selector.after(10,task())

class TagDropdown(ctk.CTkScrollableFrame):
    item_height=30
    def __init__(self, song_selector, song_entry, options, anchor_obj,  sel_cmd, custom_entry=False,width=150,**kwargs):

        super().__init__(song_selector, width=width,corner_radius=0,border_width=2,fg_color=ctk.ThemeManager.theme["CTkFrame"]["top_fg_color"], **kwargs)
        self._scrollbar.grid_configure(padx=(0, 2+4))
        self._scrollbar.configure(width=15,height=0)
        self.song_selector = song_selector
        self.song_list_frame = song_selector.song_list_frame
        self.song_entry = song_entry

        def task(custom_entry):
            x=anchor_obj.winfo_rootx() - self.song_selector.winfo_rootx() + anchor_obj.winfo_width()
            y_anc=anchor_obj.winfo_rooty() - self.song_selector.winfo_rooty() + anchor_obj.winfo_height()/2
            if y_anc < self.song_selector.winfo_height()/2:
                y=anchor_obj.winfo_rooty() - self.song_selector.winfo_rooty() + anchor_obj.winfo_height()
                anc = "ne"
                allowed_height=self.song_selector.winfo_height()-y
            else:
                y=anchor_obj.winfo_rooty() - self.song_selector.winfo_rooty()
                anc="se"
                allowed_height=y

            self.sel_cmd=sel_cmd

            # Buttons for options
            for opt in sorted(list(options)):
                btn = ctk.CTkButton(self, text=opt, height=self.item_height,command=lambda o=opt: self.select(o))
                btn.pack(pady=2, padx=5,fill="x")
            if custom_entry:
                custom_entry = ctk.CTkEntry(self, placeholder_text="Type new tag here...")
                custom_entry.bind("<Return>", lambda event: self.select(custom_entry.get()))
                custom_entry.pack(fill="x", padx=5, pady=5)
            self.place(x=x,y=y,anchor=anc)
            self.lift()

            # Bind global click to close dropdown
            self.song_selector.root.bind("<Button-1>", self.check_click_outside)

            item_height=(len(options)+(1 if custom_entry else 0))*(self.item_height+2*2)
            if item_height<0.98*allowed_height:
                self._scrollbar.grid_remove()

            self.configure(height=min(item_height,0.98*allowed_height))
        self.song_selector.after(10,task(custom_entry))

    def select(self, value):
        self.destroy()
        if self.sel_cmd:
            self.sel_cmd(value)
        self.song_selector._td=None
        self.song_entry.unhover()

    def destroy(self):
        self.song_list_frame.focus_set()
        self.place_forget()
        #for child in self.winfo_children(): child.destroy()
        # Unbind after closing
        super().destroy()

    def check_click_outside(self, event):
        """Close dropdown if user clicks outside of it."""
        # Check if click happened inside dropdown or its children
        if not str(event.widget).startswith(str(self)) and not str(event.widget).startswith(str(self._scrollbar)):
            self.destroy()    
            if self.song_selector._td == self: # free the slot if we are the currently active td
                self.song_selector._td=None   
                self.song_entry.unhover()     

class Tag_Filter_Button(ctk.CTkButton):
    def __init__(self,song_selector,tag,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.song_selector=song_selector
        self.tag=tag
        self.bind("<ButtonPress-1>",command=self.toggle)
        self.update_appearance()

    def toggle(self,event=None):
        # block if a dropdown is open
        if self.song_selector._td is not None:
            return

        if self.tag in self.song_selector.active_tags:
            self.song_selector.active_tags.remove(self.tag)
        else:
            self.song_selector.active_tags.add(self.tag)
        self.song_selector.show_entries(self.song_selector.active_tags)
        self.update_appearance()

    def update_appearance(self):
        if self.tag not in self.song_selector.active_tags:
            self.configure(fg_color=ctk.ThemeManager.theme["CTkFrame"]["border_color"],hover_color=ctk.ThemeManager.theme["CTkFrame"]["top_fg_color"])
        else:
            self.configure(fg_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"],hover_color=ctk.ThemeManager.theme["CTkButton"]["hover_color"])


class Song_Selector(ctk.CTkFrame):
    _td=None
    padding=10

    def scroll_event(self,event):
        if self._td is None:
            self.song_list_frame._mouse_wheel_all(event)

    def __init__(self, root, load_cmd, music_dir="../music/", tag_cols=3, autoset_tags_from_folders=False):
        super().__init__(
            root,
            fg_color="transparent"
        )

        self.tag_filter_frame=ctk.CTkScrollableFrame(self,border_width=0)
        self.song_list_frame=ctk.CTkScrollableFrame(self,border_width=0)
        self.tag_cols=tag_cols

        self.tag_filter_frame.grid(padx=0, pady=(0, self.padding), sticky="nsew", column=0, row=0)
        self.song_list_frame.grid(padx=0, pady=(self.padding, 0), sticky="nsew", column=0, row=1)
        self.columnconfigure(0,weight=1)
        self.rowconfigure(0,weight=1,uniform="equal")
        self.rowconfigure(1,weight=2,uniform="equal")

        self.tag_filter_frame._scrollbar.grid_configure(padx=(0, 3 + 4))
        self.tag_filter_frame._scrollbar.configure(width=12)
        self.tag_filter_frame._scrollbar.configure(height=100)

        self.song_list_frame._scrollbar.grid_configure(padx=(0, 3 + 4))
        self.song_list_frame._scrollbar.configure(width=12)
        #self.song_list_frame._scrollbar.configure(height=500)
        self.song_list_frame.columnconfigure(0, weight=1)

        self.no_songs_label=ctk.CTkLabel(self.song_list_frame._parent_canvas,text="No songs matching\nthe given tags found...", 
                                        font=ctk.CTkFont(slant="italic"),text_color=ctk.ThemeManager.theme["CTkButton"]["text_color_disabled"],
                                        padx=5,pady=5)
        self.no_tags_label=ctk.CTkLabel(self.tag_filter_frame._parent_canvas,text="No tags to show here yet...\nAdd some by hovering over\nan item in the list below!", 
                                        font=ctk.CTkFont(slant="italic"),text_color=ctk.ThemeManager.theme["CTkButton"]["text_color_disabled"],
                                        padx=5,pady=5)

        self.root=root
        music_dir_path=pl.Path(music_dir)

        file_paths=get_mp3s_in_dir(music_dir,return_subdirs=True)

        if autoset_tags_from_folders:
            def format_title(title,cap_chars=[" ","-"]):
                for c in cap_chars:
                    title=c.join([el.title() for el in title.split(c)])
                return title
            def get_relevant_parents(path):
                res=[]
                if path==music_dir_path:
                    return res
                for p in path.parents:
                    if p==music_dir_path:
                        return res
                    res.append(p)
                return res
            file_folder_tags=[]
            for path in file_paths:
                relevant_parents=get_relevant_parents(path)
                tags={format_title(el.name) for el in relevant_parents}
                if path.is_dir():
                    tags.add(format_title(path.name))
                file_folder_tags.append(tags)
        else:
            file_folder_tags=[set([]) for _ in range(len(file_paths))]

        self.song_name_to_info={el.stem + ("/" if el.is_dir() else ""):{"path":str(el),"tags":tags,"entry_obj":None} for el,tags in zip(file_paths,file_folder_tags)}

        tag_file=os.path.join(music_dir,"slayer_tags.yml")
        self.tag_file=tag_file
        if not os.path.exists(tag_file):
            with open(tag_file,"w") as f:
                yaml.dump({},f)

        with open(tag_file,"r") as f:
            saved_dict=yaml.safe_load(f)

        # remove all paths that are not valid anymore in case the file structure changed
        for song_name,info in saved_dict.items():
            if not song_name in self.song_name_to_info:
                info["path"]=None # saved info that is (currently) not found on disk
            else: 
                info["path"]=self.song_name_to_info[song_name]["path"] # update to ensure we get the current path
                info["tags"].union(self.song_name_to_info[song_name]["tags"])

        self.song_name_to_info.update(saved_dict)

        # scroll behaviour that pauses scrolling in the large frame, whenever a dropdown is open
        self.song_list_frame.bind_all("<MouseWheel>", self.scroll_event)
        self.tag_filter_frame.bind_all("<MouseWheel>", self.tag_filter_frame._mouse_wheel_all, add="+")

        self.song_name_to_entry={n:SongEntry(self,song_name=n,load_cmd=load_cmd,tags=i["tags"]) for n,i in self.song_name_to_info.items() if not i["path"] is None}
        for i,name in enumerate(self.get_tagged_songs()):
            self.song_name_to_entry[name].grid(padx=0, pady=(0, 5), sticky="nsew", column=0, row=i)
            self.song_name_to_entry[name].grid_propagate(False)
        self.visible_entry_objs=[]

        self.active_tags=set()
        self.show_entries(self.active_tags)
        self.show_tag_buttons(self.gather_available_tags())

    def show_entries(self,tag_list):
        def update_task():
            # save scroll-position
            prev_obj_count=len(self.visible_entry_objs)
            prev_scroll_view_pos=len(self.visible_entry_objs)*self.song_list_frame._parent_canvas.yview()[1]
            prev_yview_w=self.song_list_frame._parent_canvas.yview()[1]-self.song_list_frame._parent_canvas.yview()[0]
            # erase all
            entry_objs_to_add = [self.song_name_to_entry[el] for el in self.get_tagged_songs(tag_list)]
            for el in self.visible_entry_objs:
                el.grid_remove()
            self.visible_entry_objs=[]

            # no entries to show
            if not entry_objs_to_add:
                self.no_songs_label.place(relx=0.5, rely=0.2,anchor=ctk.CENTER)
            else:
                self.no_songs_label.place_forget()
                for i,obj in enumerate(entry_objs_to_add):
                    obj.grid()
                    self.visible_entry_objs.append(obj)
            # adjust scroll position if the prev. position is outside of the current list
            if len(self.visible_entry_objs)<prev_scroll_view_pos:
                self.song_list_frame._parent_canvas.yview_moveto(len(self.visible_entry_objs)/prev_obj_count-prev_yview_w)
            self.song_list_frame.update_idletasks()

            # show/hide scroll-bar depending on list-length
            if self.song_list_frame.winfo_height()>=self.song_list_frame._parent_canvas.winfo_height() and len(self.visible_entry_objs)>0:
                self.song_list_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkScrollbar"]["button_color"])
            else:
                self.song_list_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
            print(self.song_list_frame._parent_canvas.yview(),self.song_list_frame.winfo_height(),self.song_list_frame._parent_canvas.winfo_height())
        self.root.after(10,update_task())

    def show_tag_buttons(self, tag_list):
        def update_task():
            # erase all
            for child in self.tag_filter_frame.winfo_children(): child.destroy()
            tags_to_show=sorted(list(tag_list)+["Untagged"])

            # no entries to show
            if tags_to_show==["Untagged"]:
                self.no_tags_label.place(relx=0.5, rely=0.5,anchor=ctk.CENTER)
            else:
                self.no_tags_label.place_forget()

                av_space=self.tag_filter_frame.winfo_width()
                # automatic determination of columns
                #cols=max(1,int(av_space/(120+10)))
                cols=self.tag_cols
                rows=max(1,int(np.ceil(len(tags_to_show)/cols)))
                for i in range(cols):
                    self.tag_filter_frame.columnconfigure(i, weight=1)
                for i in range(rows):
                    self.tag_filter_frame.rowconfigure(i, weight=1)

                for i,tag in enumerate(tags_to_show):
                    btn=Tag_Filter_Button(self, tag, self.tag_filter_frame, text=tag, width=120,corner_radius=200)
                    btn.grid(padx=5, pady=5, sticky="nsew", row=int(i/cols),column=int(i%cols))
            
            self.tag_filter_frame.update_idletasks()

            # show/hide scroll-bar depending on list-length
            if self.tag_filter_frame.winfo_height()>=self.tag_filter_frame._parent_canvas.winfo_height() and len(tags_to_show)>1:
                self.tag_filter_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkScrollbar"]["button_color"])
            else:
                self.tag_filter_frame._scrollbar.configure(button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
            
        self.root.after(10,update_task())

    def gather_available_tags(self):
        all_tags=[info["tags"] for info in self.song_name_to_info.values() if info["path"] is not None]
        if len(all_tags)<2:
            return all_tags
        return all_tags[0].union(*all_tags[1:])

    def get_tagged_songs(self,tag_list=None):
        res_files=[]
        res_dirs=[]
        for song_name,info in self.song_name_to_info.items():
            # only return songs that have a known file location
            if info["path"] is not None and (not tag_list or all(tag in info["tags"] for tag in tag_list) or (not info["tags"] and "Untagged" in tag_list)):
                if song_name[-1]=="/":
                    res_dirs.append(song_name)
                else:
                    res_files.append(song_name)
        return sorted(res_files)+sorted(res_dirs)

    def add_tag(self,song_name,tag):
        # update local info
        if not tag=="Untagged": # forbidden tag
            self.song_name_to_info[song_name]["tags"].add(tag)
            self.refresh_tags(song_name)

    def remove_tag(self,song_name,tag):
        # update local info
        self.song_name_to_info[song_name]["tags"].discard(tag)
        self.refresh_tags(song_name)

    def refresh_tags(self,song_name):
        # update entry-UI
        self.song_name_to_entry[song_name].set_tags(self.song_name_to_info[song_name]["tags"])

        # update tag-filters
        av_tags=self.gather_available_tags()
        self.show_tag_buttons(av_tags)
        self.active_tags=self.active_tags.intersection(av_tags) # delete active-tags that don't exist anymore to avoid a deadlock
        
        # update displayed entries
        self.show_entries(self.active_tags)

        # update file
        with open(self.tag_file,"w") as f:
            yaml.dump(self.song_name_to_info,f)

if __name__=="__main__":
    root = ctk.CTk()
    root.title('SLayer 4.0')

    SoSel = Song_Selector(root,load_cmd=lambda: None)
    SoSel.add_tag("Army Charge","ambience")
    SoSel.pack(fill="both", expand=True, padx=10, pady=10)

    root.mainloop()
