import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as fd
import os
import subprocess
import math
import SMan
from PIL import Image, ImageTk
from threading import Thread
import time

class Slot:

    padx=0
    ## Play Button
    def Btoggle_play(self,event):
        if not self.busy and self.player!=None:    
            if not self.player.busy:
                self.player.toggle()
                if self.player.playing:
                    self.GUI.playing_slots+=1
                    self.GUI.update_MP()
                    self.play_button["image"]=self.pause_image
                else:
                    self.GUI.playing_slots-=1
                    self.GUI.update_MP()
                    self.play_button["image"]=self.play_image
    ## FX Button
    def Btoggle_fx(self,event):
        if not self.busy and self.player!=None:
            self.player.toggle_fx()
            if self.player.fx:
                self.fx_button["image"]=self.fx_image
            else:
                self.fx_button["image"]=self.noFx_image

    def destroy(self):
        if self.player!=None:
            self.player.destroy()

    def __init__(self, GUI, parent_frame, idx):
        self.parent_frame=parent_frame
        self.GUI=GUI
        self.idx=idx
        self.player=None
        self.file=None
        self.busy=False
        #label=file.split("/")[-1][:-4]
        frame=ttk.LabelFrame(parent_frame,text="",labelanchor="n")

        self.selected_sound = tk.StringVar()
        self.sound_selector=ttk.Combobox(frame, values=self.GUI.sound_file_names,width=18,textvariable=self.selected_sound)
        self.sound_selector.grid(column=0,row=0,columnspan=4,pady=5)
        
        def sound_selected(event):
            def thr_handle_selection(entry):
                print("Thread entered")
                self.busy=True
                # disable UI for loading
                self.slider["state"]="disabled"
                self.play_button["image"]=self.play_disabled_image
                self.fx_button["image"]=self.fx_disabled_image
                self.remove_button["image"]=self.remove_disabled_image
                self.sound_selector["state"]="disabled"

                # listed entry: load from sound-file list
                if entry in self.GUI.sound_file_names:
                    file="../music/{}.mp3".format(self.selected_sound.get())
                    title=entry
                # custom entry: attempt to download from youtube
                else: 
                    try:
                        print("Downloading link {}...".format(entry))
                        p=subprocess.Popen("yt-dlp -o \"../music/%(title)s.%(ext)s\" -x --audio-format \"mp3\" --no-playlist --restrict-filename \"" + entry + "\"",shell=True)
                        
                        #p=subprocess.Popen("yt-dlp -o \"../music/%(title)s.%(ext)s\" -x --audio-format \"mp3\" --no-playlist --restrict-filename \"" + entry + "\"",shell=True)
                        p.wait()
                        #title=p.communicate()[0].strip().decode('ascii')
                        
                        # update file-list
                        time.sleep(1.0)
                        before_names=self.GUI.sound_file_names.copy()
                        self.GUI.update_sound_files()
                        title=""
                        for sound in self.GUI.sound_file_names:
                            if not sound in before_names:
                                title=sound
                                break
                        print("Sound \"{}\" downloaded!".format(title))
                        file="../music/{}.mp3".format(title)
                    except Exception as e:
                        print(e)
                        print("There was a problem loading {}. File was not loaded.".format(entry))
                        self.busy=False 
                        return

                # if we already play this file dont change anything
                if file==self.file:
                    self.busy=False 
                    return
                self.file=file
                # if this is the first selection add a new slot to the GUI
                # otherwise we kill the existing player and initialize a new one with the updated sound
                if self.player==None:
                    self.GUI.add_slot()
                else:
                    if self.player.playing:
                        self.GUI.playing_slots-=1
                    self.player.destroy()
                self.player=SMan.SoundSlot(file,fade_times=(2,2),autostart=False)
                print("Sound \"{}\" loaded!".format(entry))
                # reset UI
                self.play_button["image"]=self.play_image
                self.fx_button["image"]=self.noFx_image
                self.sound_selector.set(file.split("/")[-1][:-4])
                self.slider.set(0.5)

                # enable UI after loading
                self.slider["state"]="normal"
                self.play_button["image"]=self.play_image
                self.fx_button["image"]=self.noFx_image
                self.remove_button["image"]=self.remove_image
                self.sound_selector["state"]="normal"

                self.busy=False 
                return

            print("Sound Selected")
            if not self.busy:
                entry=self.selected_sound.get()
                thr = Thread(target=thr_handle_selection,args=(entry,))
                thr.start()

        self.sound_selector.bind('<<ComboboxSelected>>', sound_selected)
        self.sound_selector.bind('<Return>', sound_selected)
        frame.pack()
        self.frame=frame

        self.play_image =ImageTk.PhotoImage(Image.open("../images/play.png").resize((30,30)))
        self.pause_image=ImageTk.PhotoImage(Image.open("../images/pause.png").resize((30,30)))
        self.play_disabled_image =ImageTk.PhotoImage(Image.open("../images/play_grey.png").resize((30,30)))
        self.pause_disabled_image=ImageTk.PhotoImage(Image.open("../images/pause_grey.png").resize((30,30)))

        self.play_button=ttk.Label(frame, image=self.play_disabled_image)
        self.play_button.grid(column=0, row=1,padx=self.padx)
        self.play_button.bind("<Button-1>", self.Btoggle_play)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((30,30)))
        self.noFx_image=ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((30,30)))
        self.fx_disabled_image =ImageTk.PhotoImage(Image.open("../images/fx_grey.png").resize((30,30)))
        self.fx_button=ttk.Label(frame, image=self.fx_disabled_image)
        self.fx_button.grid(column=1, row=1,padx=self.padx)
        self.fx_button.bind("<Button-1>", self.Btoggle_fx)

        ## Volume Slider
        def slider_changed(event):
            if not self.busy and self.player!=None:
                self.player.set_volume(float(event))

        self.slider = ttk.Scale(frame,from_=0,to=1,orient='horizontal',command=slider_changed)
        self.slider.grid(column=2,row=1,padx=self.padx)
        self.slider.set(0.5)
        self.slider["state"]="disabled"
        
        ## Remove Button
        def remove_slot(event):
            if not self.busy and self.player!= None:
                if self.player.playing:
                    self.GUI.playing_slots-=1
                self.GUI.remove_entity(self.idx)

        self.remove_image =ImageTk.PhotoImage(Image.open("../images/quit.png").resize((30,30)))
        self.remove_disabled_image =ImageTk.PhotoImage(Image.open("../images/quit_grey.png").resize((30,30)))
        self.remove_button=ttk.Label(frame, image=self.remove_image)
        self.remove_button.grid(column=3, row=1,padx=self.padx)
        self.remove_button.bind("<Button-1>", remove_slot)



padding=10
cell_width=230
cell_height=100
bottom_row_offset=30
text_offset=10
class GUI:
    maxRows=5
    maxCols=2
    runningID=0
    def add_slot(self):
        if self.cells<self.maxRows*self.maxCols:
            self.cells+=1
            # if y is larger than maxRows switch to next column   
            cols=math.ceil(self.cells/self.maxRows)
            rows=min(self.cells,self.maxRows)
            y=((self.cells-1)%self.maxRows)
            x=cols-1

            self.root.geometry("{}x{}".format(cols*(cell_width+padding)+padding,rows*(cell_height+padding)+bottom_row_offset))
            self.root.columnconfigure(x,weight=1)
            self.root.rowconfigure(y,weight=1)

            frame=ttk.Frame(self.root,width=cell_width, height=cell_height)
            frame.place(x=x*cell_width+x*padding+2*padding,y=y*(cell_height+padding-text_offset)-text_offset+padding)
            #frame.grid(column=x,row=y)
            
            slot=Slot(self,frame,self.runningID)
            self.runningID+=1
            self.entities.append((slot,frame))
            self.mP_frame.place(relx=0.5,y=min(self.cells,self.maxRows)*(cell_height+padding)+0.2*bottom_row_offset, anchor="c")

    def update_MP(self):
        if self.playing_slots>0:
            self.play_button["image"]=self.pause_image
        else:
            self.play_button["image"]=self.pause_disabled_image

    def add_masterPlayer(self):
        cols=math.ceil(self.cells/self.maxRows)
        rows=min(self.cells,self.maxRows)
        self.mP_frame=ttk.Frame(self.root,width=cell_width, height=cell_height)
        self.mP_frame.place(relx=0.5,y=min(self.cells,self.maxRows)*(cell_height+padding)+0.2*bottom_row_offset, anchor="c")

        ## Play Button
        def stop_all_play(event):
            for slot,_ in self.entities:
                if slot.player!=None and slot.player.playing:
                    slot.Btoggle_play(None)
        self.pause_image =ImageTk.PhotoImage(Image.open("../images/pause_black.png").resize((30,30)))
        self.pause_disabled_image =ImageTk.PhotoImage(Image.open("../images/pause_grey.png").resize((30,30)))
        self.play_button=ttk.Label(self.mP_frame, image=self.pause_disabled_image)
        self.play_button.grid(column=0, row=0)
        self.play_button.bind("<Button-1>", stop_all_play)

        ## FX On Button
        def activate_all_fx(event):
            for slot,_ in self.entities:
                if slot.player!=None and not slot.player.fx:
                    slot.Btoggle_fx(None)

        self.fx_image =ImageTk.PhotoImage(Image.open("../images/fx.png").resize((30,30)))
        self.fx_button=ttk.Label(self.mP_frame, image=self.fx_image)
        self.fx_button.grid(column=1, row=0)
        self.fx_button.bind("<Button-1>", activate_all_fx)

        ## FX On Button
        def deactivate_all_fx(event):
            for slot,_ in self.entities:
                if slot.player!=None and slot.player.fx:
                    slot.Btoggle_fx(None)

        self.no_fx_image =ImageTk.PhotoImage(Image.open("../images/no_fx.png").resize((30,30)))
        self.deact_fx_button=ttk.Label(self.mP_frame, image=self.no_fx_image)
        self.deact_fx_button.grid(column=2, row=0)
        self.deact_fx_button.bind("<Button-1>", deactivate_all_fx)


    def remove_entity(self,remove_idx):
        # only add new cells if there is more than one!
        if self.cells>1:
            i=0
            for i in range(len(self.entities)):
                if self.entities[i][0].idx==remove_idx:
                    break
            self.cells-=1
            slot,frame=self.entities.pop(i)
            slot.destroy()
            frame.destroy()
            self.replace_frames()
            # if the last slot has no loader i.e. is playing something we add a new slot 
            if self.entities[-1][0].player!=None:
                self.add_slot()

    def replace_frames(self):
        cols=math.ceil(self.cells/self.maxRows)
        rows=min(self.cells,self.maxRows)

        self.root.geometry("{}x{}".format(cols*(cell_width+padding)+padding,rows*(cell_height+padding)+bottom_row_offset))

        for i,(_,frame) in enumerate(self.entities):
            y=i%self.maxRows
            x=int(i/self.maxRows)
            frame.place(x=x*cell_width+x*padding+2*padding,y=y*(cell_height+padding-text_offset)-text_offset+padding)
        self.mP_frame.place(relx=0.5,y=min(self.cells,self.maxRows)*(cell_height+padding)+0.2*bottom_row_offset, anchor="c")

    def update_sound_files(self):
        self.sound_file_names=[]
        for dirpath,subdirs,files in os.walk("../music"):
            if not "_fx" in dirpath:
                for file in files:
                    if file.endswith(".mp3"):
                        predir="/".join(dirpath.split("/")[2:])
                        if predir!="":
                            predir+="/"
                        self.sound_file_names.append(predir+file[:-4])
        for slot,_ in self.entities:
            slot.sound_selector["values"]=self.sound_file_names



    def __init__(self):

        root = tk.Tk()
        root.title('SLayer 1.0')
        root.resizable(False, False)

        self.root=root
        self.cells=0
        self.entities=[]
        self.playing_slots=0
        self.update_sound_files()
        self.add_masterPlayer()

        self.add_slot()
        root.mainloop()
        

if __name__=="__main__":
    GUI()