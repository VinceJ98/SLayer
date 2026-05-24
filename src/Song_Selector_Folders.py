import customtkinter as ctk
from pathlib import Path

def get_file_tree(path, filter_fct=lambda path: True):
    path = Path(path)

    node = {
        "path": path,
        "is_dir": path.is_dir()
    }

    if path.is_dir():
        children = []
        try:
            entries = sorted(
                path.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower())
            )
            entries = [e for e in entries if filter_fct(e)]

        except PermissionError:
            entries = []

        # don't include directories that have no valid files or subdirs. within
        if not entries:
            return None

        for entry in entries:
            entry_ft=get_file_tree(entry,filter_fct=filter_fct)
            if entry_ft:
                children.append(entry_ft)
        if children:
            node["children"] = children
    return node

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

    def single_click(self, event):
        # only distinguish between single- and double-click if there are children to expand
        if self.children_data:
            # Delay execution slightly to distinguish double-clicking
            self.single_click_job = self.after(
                self.DOUBLE_CLICK_DELAY,
                self.toggle
            )
        else:
            self.load_cmd(self.path)
    def double_click(self, event):
        # only distinguish between single- and double-click if there are children to expand
        if self.children_data:
            # Cancel pending single click
            if self.single_click_job is not None:
                self.after_cancel(self.single_click_job)
                self.single_click_job = None
        self.load_cmd(self.path)

    def __init__(self, root, path, load_cmd, children=None, depth=0):
        super().__init__(root, fg_color="transparent")

        self.children_data = children or []
        self.depth = depth
        self.expanded = True
        self.path = path
        self.load_cmd = load_cmd

        self.single_click_job = None

        prefix = "▼ " if self.children_data else ""
        self.button = ctk.CTkButton(
            self,
            text=prefix + path.name,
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
            padx=(self.padding+self.depth * self.INDENT, self.padding),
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

        self.toggle()

    def toggle(self):
        self.expanded = not self.expanded
        if self.expanded:
            self.children_frame.pack(fill="x")
            self.button.configure(
                text=self.button.cget("text").replace("▶", "▼")
            )
        else:
            self.children_frame.pack_forget()
            self.button.configure(
                text=self.button.cget("text").replace("▼", "▶")
            )

class Song_Selector(ctk.CTkScrollableFrame):
    def __init__(self, root, load_cmd, music_dir="../music/"):
        super().__init__(root, fg_color="transparent")

        tree = get_file_tree(path="../music/",filter_fct=lambda p: (p.name[0]!="_" and p.name[0]!=".") and (p.is_dir() or p.name.split(".")[-1]=="mp3"))

        for item in tree["children"]:
            node = Selector_Node(
                self,
                path=item["path"],
                load_cmd=load_cmd,
                children=item.get("children", [])
            )

            node.pack(fill="x")

if __name__=="__main__":
    ctk.set_appearance_mode("dark")

    root = ctk.CTk()
    root.geometry("400x400")

    tree = Song_Selector(root,load_cmd=lambda p: print("Loaded {}".format(p)))
    tree.pack(fill="both", expand=True, padx=8, pady=8)

    root.mainloop()
