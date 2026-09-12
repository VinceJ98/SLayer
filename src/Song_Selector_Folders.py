import customtkinter as ctk
from pathlib import Path

def get_file_tree(path, filter_fct=lambda path: True, extension=".mp3"):
    path = Path(path)

    # invalid file
    if not (path.is_dir() or path.suffix==extension):
        return None,None

    node = {
        "path": path,
        "is_dir": path.is_dir()
    }
    target_entries=[path]  if path.suffix==extension else []
    if path.is_dir():
        children = []
        try:
            entries = sorted(
                path.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower())
            )
            all_entries = [e for e in entries if filter_fct(e) and (e.suffix==extension or e.is_dir())]
            target_entries = [e for e in all_entries if e.suffix==extension]
        except PermissionError:
            all_entries = []
            target_entries = []

        for entry in all_entries:
            entry_ft,entry_te=get_file_tree(entry,filter_fct=filter_fct)
            if entry_ft:
                children.append(entry_ft)
            if entry_te:
                target_entries.append(entry_te)
        if children:
            node["children"] = children

        # don't include directories that contain no valid target file
        if not target_entries:
            return None,None

    return node,target_entries

def get_mp3s_in_dir(path, return_subdirs=False):
    path=Path(path)
    entries=[]

    for p in path.iterdir():
        if p.suffix==".mp3":
            entries.append(p)
        elif p.is_dir() and p.name[0]!="_":
            entries+=get_mp3s_in_dir(p,return_subdirs=return_subdirs)
    if len(entries)>0 and return_subdirs:
        entries.append(path)
    return entries

class Selector_Node(ctk.CTkFrame):
    INDENT = 24
    DOUBLE_CLICK_DELAY=150
    padding=1
    load_cooldown= 200 # ms that the button will be disabled after initiating a load command

    def single_click(self, event):
        # only distinguish between single- and double-click if there are children to expand
        if self.children_data:
            # Delay execution slightly to distinguish double-clicking
            self.single_click_job = self.after(
                self.DOUBLE_CLICK_DELAY,
                self.toggle
            )
        else:
            if self.button.cget("state")!="disabled":
                self.button.configure(state="disabled")
                self.load_cmd(self.path)
                self.root.after(self.load_cooldown,lambda: self.button.configure(state="normal"))
    def double_click(self, event):
        # only distinguish between single- and double-click if there are children to expand
        if self.children_data:
            # Cancel pending single click
            if self.single_click_job is not None:
                self.after_cancel(self.single_click_job)
                self.single_click_job = None
        if self.button.cget("state")!="disabled":
            self.button.configure(state="disabled")
            self.load_cmd(self.path)
            self.root.after(self.load_cooldown,lambda: self.button.configure(state="normal"))

    def __init__(self, root, path, load_cmd, children=None, depth=0):
        super().__init__(root, fg_color="transparent")

        self.root = root
        self.children_data = children or []
        self.depth = depth
        self.expanded = True
        self.path = path
        self.load_cmd = load_cmd

        prefix = "▼ " if self.children_data else ""
        self.text=prefix + path.stem

        self.single_click_job = None

        
        self.button = ctk.CTkButton(
            self,
            text=self.text,
            anchor="w",
            height=30,
            corner_radius=10,
            fg_color="transparent",
            hover_color=("gray80", "gray25"),
            text_color=("black", "white"),
            border_width=0
        )
        self.button.bind("<Button-1>",self.single_click)
        self.button.bind("<Double-Button-1>",self.double_click)

        self.button.pack(
            fill="x",
            padx=(self.depth * self.INDENT, self.padding),
            pady=self.padding
        )

        self.children_frame = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )

        self.children_frame.pack(fill="x")
        self.child_nodes = []

        for child in self.children_data:
            node = Selector_Node(
                root=self.children_frame,
                path=child["path"],
                load_cmd=load_cmd,
                children=child.get("children", []),
                depth=depth + 1
            )

            node.pack(fill="x")
            self.child_nodes.append(node)

        self.collapse()

    def toggle(self):
        if not self.expanded:
            self.expand()
        else:
            self.collapse()

    def collapse(self):
        self.children_frame.pack_forget()
        self.button.configure(text=self.button.cget("text").replace("▼", "▶"))
        self.expanded=False

    def expand(self):
        self.children_frame.pack(fill="x")
        self.button.configure(
            text=self.button.cget("text").replace("▶", "▼")
        )
        self.expanded=True

    def filter(self,query):
        #self.pre_filter_expanded=self.expanded

        self_matched=False
        if query.lower() in self.text.lower():
            self_matched=True
        else:
            self.button.configure(text_color="grey",state='disabled')

        child_matched=False
        for cnode in self.child_nodes:
            child_matched = cnode.filter(query.lower()) or child_matched

        # one of the children matched the query, so we have to expand
        if child_matched:
            if not self.expanded:
                self.expand()
        elif self_matched and not child_matched:
            if self.expanded:
                self.collapse()
        elif not self_matched:
            self.pack_forget()
        return self_matched or child_matched

    def reset(self):
        self.button.configure(text_color=("black", "white"),state="normal")
        self.pack(fill="x")

        for cnode in self.child_nodes:
            cnode.pack_forget()
        for cnode in self.child_nodes:
            cnode.reset()

        if self.expanded:
            self.collapse()


class Song_Selector(ctk.CTkFrame):
    prev_query=""
    def filter(self,query):
        self.folder_selector._parent_canvas.yview_moveto(0.0)

        # don't need to reset if the filter is only a more narrow subset of the previous query
        if self.prev_query.lower() not in query.lower():
            self.reset()
        self.prev_query = query

        for node in self.root_nodes:
            node.filter(query)

    def reset(self):
        for node in self.root_nodes:
            node.pack_forget()
            node.reset()
            

    def __init__(self, root, load_cmd, music_dir,**kwargs):
        super().__init__(root,**kwargs)

        self.search_box = ctk.CTkFrame(self,fg_color="transparent")
        self.search_field = ctk.CTkEntry(self.search_box,placeholder_text="Search...")

        #def unfocus_entry(event):
            # If the click was not inside the entry
        #    if event.widget != self.search_field:
        #        self.focus_set()
        #self.bind("<Button-1>", unfocus_entry)
        
        def clear_text():
            self.search_field.delete(0, "end")
            self.clear_search_button.pack_forget()
            self.reset()

        def text_entered_event(event=None):
            search_text=self.search_field.get()

            if search_text:
                # filter and display songs
                self.filter(search_text)

                # display clear-text button if there is text in the field
                if not self.clear_search_button.winfo_ismapped():
                    self.clear_search_button.pack(side="right", padx=5)
            else:
                self.clear_search_button.pack_forget()
                self.reset()

        self.clear_search_button = ctk.CTkButton(
            self.search_box,
            text="✕",
            width=28,
            command=clear_text,
            fg_color="transparent",
            text_color=("grey50","white"),
            border_width=0,
        )

        self.search_field.bind("<KeyRelease>", text_entered_event)
        self.search_field.pack(side=ctk.LEFT,expand=True,fill="x")
        #self.clear_search_button.pack(side=ctk.LEFT)
        #self.clear_search_button.place(relx=0.95, rely=0.5, anchor="center")
        self.search_box.pack(side=ctk.TOP,fill="x",padx=10,pady=(10,5))

        self.folder_selector=ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.folder_selector._scrollbar.configure(width=15,height=0,button_color=ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
        self.folder_selector.pack(side=ctk.TOP,expand=True,fill="both",padx=(5,10),pady=(0,5))

        tree,_ = get_file_tree(path=music_dir,filter_fct=lambda p: p.name[0]!="_" and p.name[0]!=".",extension=".mp3")
        self.root_nodes =[]
        #self.entry_dict={}
        for item in tree["children"]:
            node = Selector_Node(
                self.folder_selector,
                path=item["path"],
                load_cmd=load_cmd,
                children=item.get("children", [])
            )
            node.pack(fill="x")
            self.root_nodes.append(node)

            #self.entry_dict.update({item["path"].stem:node})

if __name__=="__main__":
    ctk.set_appearance_mode("dark")

    root = ctk.CTk()
    root.geometry("400x400")

    tree = Song_Selector(root,music_dir="../",load_cmd=lambda p: print("Loaded {}".format(p)))
    tree.pack(fill="both", expand=True, padx=8, pady=8)

    root.mainloop()
