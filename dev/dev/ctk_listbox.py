"""
Custom ListBox for ctk
Author: Akash Bora
"""

import customtkinter as ctk
import ast
from functools import partial


class SongEntry(ctk.CTkFrame):
    img_size=30

    def __init__(self, song_selector, 
                 title,tags,
                 tag_dropdown,
                 fg_color="transparent",
                 hover_color=ctk.ThemeManager.theme["CTkButton"]["hover_color"],
                 active_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"],
                 corner_radius=10,
                 **kwargs):
        super().__init__(song_selector, fg_color=fg_color, corner_radius=corner_radius, **kwargs)

        self.song_selector = song_selector
        self.default_color = fg_color
        self.hover_color = hover_color
        self.active_color = active_color
        self.tag_dropdown = tag_dropdown

        self.title_label=ctk.CTkLabel(self, text=title)
        self.title_label.pack(side=ctk.LEFT,padx=10,pady=5)

        self.tags_label=ctk.CTkLabel(self, text="("+", ".join(tags)+")", font=ctk.CTkFont(slant="italic"),text_color=ctk.ThemeManager.theme["CTkButton"]["text_color_disabled"])
        self.tags_label.pack(side=ctk.RIGHT,padx=10,pady=5)

        #self.load_img =ctk.CTkImage(Image.open("../icons/play_blue.png"),size=(self.img_size,self.img_size))
        #self.load_button=ctk.CTkLabel(self, text=None, image=self.load_img)
        self.load_button = ctk.CTkButton(self, text="Load",width=50,corner_radius=200)

        #self.add_tag_img = ctk.CTkImage(Image.open("../icons/play_blue.png"),size=(self.img_size,self.img_size))
        #self.add_tag_button = ctk.CTkLabel(self, text=None, image=self.add_tag_img)
        self.add_tag_button = ctk.CTkButton(self, text="Add Tag", width=0,corner_radius=200)
        self.add_tag_button.configure(command= lambda : self.tag_dropdown.show(
                                                        options = self.song_selector.gather_available_tags(),
                                                        anchor_obj=self.add_tag_button,
                                                        sel_cmd=lambda val: print("Add Tag: ",val),
                                                        custom_entry=True))

        #self.rmv_tag_img = ctk.CTkImage(Image.open("../icons/play_blue.png"),size=(self.img_size,self.img_size))
        #self.rmv_tag_button = ctk.CTkLabel(self, text=None, image=self.rmv_tag_img)
        self.rmv_tag_button = ctk.CTkButton(self, text="Remove Tag", width=0,corner_radius=200)
        self.rmv_tag_button.configure(command= lambda : self.tag_dropdown.show(
                                                        options = tags,
                                                        anchor_obj=self.rmv_tag_button,
                                                        sel_cmd=lambda val: print("Remove Tag: ",val),
                                                        custom_entry=False))


        for el in (self,self.title_label,self.tags_label,self.load_button, self.add_tag_button, self.rmv_tag_button):
            el.bind("<Enter>", self.on_enter, add="+")
            el.bind("<Leave>", self.on_leave, add="+")
            #el.bind("<ButtonPress-1>", self.on_enter)
            #el.bind("<ButtonRelease-1>", self.on_enter)

        self.entered=False


    def on_enter(self, event=None):
        if not self.entered:
            self.entered=True
            self.configure(fg_color=self.hover_color)
            self.tags_label.pack_forget()
            self.rmv_tag_button.pack(side=ctk.RIGHT,padx=(2,4))
            self.add_tag_button.pack(side=ctk.RIGHT,padx=2)
            self.load_button.pack(side=ctk.RIGHT,padx=(0,2))
            self.song_selector.after(10,self.song_selector.update_idletasks())

    def on_leave(self, event=None):
        if  (self.winfo_pointery()<=self.winfo_rooty() or self.winfo_pointery()>=(self.winfo_rooty()+self.winfo_height())) \
        or (self.winfo_pointerx()<=self.winfo_rootx() or self.winfo_pointerx()>=(self.winfo_rootx()+self.winfo_width())):
            self.entered=False
            self.configure(fg_color=self.default_color)
            self.load_button.pack_forget()
            self.add_tag_button.pack_forget()
            self.rmv_tag_button.pack_forget()
            self.tags_label.pack(side=ctk.RIGHT,padx=10)
            self.song_selector.after(10,self.song_selector.update_idletasks())


class CTkListbox(ctk.CTkScrollableFrame):
    def __init__(
        self,
        master: any,
        height: int = 100,
        width: int = 150,
        highlight_color: str = "default",
        fg_color: str = "transparent",
        bg_color: str = None,
        text_color: str = "default",
        hover_color: str = "default",
        button_color: str = "default",
        border_width: int = 3,
        font: tuple = None,
        multiple_selection: bool = False,
        listvariable=None,
        hover: bool = True,
        command=None,
        wraplength=0,
        justify="left",
        **kwargs,
        ):

        self.buttons = {}
        self.bindings = {}

        super().__init__(
            master,
            width=width,
            height=height,
            fg_color=fg_color,
            border_width=border_width,
            **kwargs,
        )
        self._scrollbar.grid_configure(padx=(0, border_width + 4))
        self._scrollbar.configure(width=12)

        if bg_color:
            super().configure(bg_color=bg_color)

        self.select_color = (
            ctk.ThemeManager.theme["CTkButton"]["fg_color"]
            if highlight_color == "default"
            else highlight_color
        )
        self.text_color = (
            ctk.ThemeManager.theme["CTkLabel"]["text_color"]
            if text_color == "default"
            else text_color
        )
        self.hover_color = (
            ctk.ThemeManager.theme["CTkButton"]["hover_color"]
            if hover_color == "default"
            else hover_color
        )
        
        if not font:
            self.font = ctk.CTkFont(ctk.ThemeManager.theme["CTkFont"]["family"],13)
        else:
            if isinstance(font, ctk.CTkFont):
                self.font = font
            else:
                if isinstance(font, tuple):
                    self.font = ctk.CTkFont(*font)
                else:
                    self.font = ctk.CTkFont(ctk.ThemeManager.theme["CTkFont"]["family"],13)
                    
        self.button_fg_color = (
            "transparent" if button_color == "default" else button_color
        )

        if justify == "left":
            self.justify = "w"
        elif justify == "right":
            self.justify = "e"
        else:
            self.justify = "c"

        self.command = command
        self.multiple = multiple_selection
        self.selected = None
        self.hover = hover
        self.end_num = 0
        self.selections = []
        self.selected_index = 0
        self.wraplength = wraplength
        self._scrollbar.configure(height=height)
        self.columnconfigure(0, weight=1)

    def insert_song(self, index, title, tags, tag_dropdown, update=True, **args):
        if str(index).lower() == "end":
            index = f"END{self.end_num}"
            self.end_num += 1

        if index in self.buttons:
            self.buttons[index].destroy()

        self.buttons[index] = SongEntry(
            self,
            title=title,
            tags=tags,
            tag_dropdown=tag_dropdown,
            fg_color=self.button_fg_color,
            #anchor=self.justify,
            #text_color=self.text_color,
            #font=self.font,
            hover_color=self.hover_color,
            **args,
        )

        if type(index) is int:
            self.buttons[index].grid(padx=0, pady=(0, 5), sticky="nsew", column=0, row=index)
        else:
            self.buttons[index].grid(padx=0, pady=(0, 5), sticky="nsew", column=0)
          
        return self.buttons[index]
    
    def destroy(self):
        for i in self.buttons:
            self.buttons[i].destroy()
        self._scrollbar.destroy()
        super().destroy()
        
        self._parent_frame.destroy()
        self._parent_canvas.destroy()
        
    def delete(self, index, last=None):
        """delete options from the listbox"""
        if str(index).lower() == "all":
            self.deactivate("all")
            for i in self.buttons:
                self.buttons[i].destroy()
                self.update()
            self.buttons = {}
            self.end_num = 0
            return

        if str(index).lower() == "end":
            self.end_num -= 1
            if len(self.buttons.keys())>0:
                index = list(self.buttons.keys())[-1]
            if index not in self.buttons:
                return
        else:
            if int(index) >= len(self.buttons):
                return
            if not last:
                index = list(self.buttons.keys())[int(index)]

        if last:
            if str(last).lower() == "end":
                last = len(self.buttons) - 1
            elif int(last) >= len(self.buttons):
                last = len(self.buttons) - 1

            deleted_list = []
            for i in range(int(index), int(last) + 1):
                list(self.buttons.values())[i].destroy()
                deleted_list.append(list(self.buttons.keys())[i])
                self.update()
            for i in deleted_list:
                del self.buttons[i]
        else:
            self.buttons[index].destroy()
            if self.multiple:
                if self.buttons[index] in self.selections:
                    self.selections.remove(self.buttons[index])
            del self.buttons[index]
        
    def size(self):
        """return total number of items in the listbox"""
        return len(self.buttons.keys())

    def see(self, index):
        """Move the frame to the specific button position, placing it at the top."""
        if index in self.buttons:
            button = self.buttons[index]
        elif isinstance(index, int) and 0 <= index < len(self.buttons):
            button = list(self.buttons.values())[index]
        else:
            if isinstance(index, int) and index >= len(self.buttons):
                self._scrollbar._command("moveto", 1.0)
                return
            return  # Invalid index

        button_y = button.winfo_y()
        scroll_region = self._parent_canvas.bbox("all")
        if scroll_region:
            scroll_height = scroll_region[3]
        else:
            return

        self._parent_canvas.yview_moveto(button_y / scroll_height)
            
    def configure(self, **kwargs):
        """configurable options of the listbox"""

        if "hover_color" in kwargs:
            self.hover_color = kwargs.pop("hover_color")
            for i in self.buttons.values():
                i.configure(hover_color=self.hover_color)
        if "button_color" in kwargs:
            self.button_fg_color = kwargs.pop("button_color")
            for i in self.buttons.values():
                i.configure(fg_color=self.button_fg_color)
        if "highlight_color" in kwargs:
            self.select_color = kwargs.pop("highlight_color")
            if self.selected:
                self.selected.configure(fg_color=self.select_color)
            if len(self.selections) > 0:
                for i in self.selections:
                    i.configure(fg_color=self.select_color)
        if "text_color" in kwargs:
            self.text_color = kwargs.pop("text_color")
            for i in self.buttons.values():
                i.configure(text_color=self.text_color)
        if "font" in kwargs:
            self.font = kwargs.pop("font")
            for i in self.buttons.values():
                i.configure(font=self.font)
        if "command" in kwargs:
            self.command = kwargs.pop("command")
        if "hover" in kwargs:
            self.hover = kwargs.pop("hover")
            for i in self.buttons.values():
                i.configure(hover=self.hover)
        if "justify" in kwargs:
            self.justify = kwargs.pop("justify")
            if self.justify == "left":
                self.justify = "w"
            elif self.justify == "right":
                self.justify = "e"
            else:
                self.justify = "c"
            for i in self.buttons.values():
                i.configure(anchor=self.justify) 
        if "height" in kwargs:
            self._scrollbar.configure(height=kwargs["height"])
        if "multiple_selection" in kwargs:
            self.multiple = kwargs.pop("multiple_selection")
        
        super().configure(**kwargs)

    def cget(self, param):
        if param=="hover_color":
            return self.hover_color
        if param=="button_color":
            return self.button_fg_color
        if param=="highlight_color":
            return self.select_color
        if param=="text_color":
            return self.text_color
        if param=="font":
            return self.font
        if param=="hover":
            return self.hover
        if param=="justify":
            return self.justify
        return super().cget(param)
    