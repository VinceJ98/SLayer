import os,sys,random,time
import numpy as np
from threading import Thread
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as fd
import customtkinter as ctk
import subprocess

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

with open("file_data.csv","w") as f:
    f.write("")

def write_data(path,tag):
    file_paths=get_mp3s_in_dir(path,True)

    with open("file_data.csv","a") as f:
        for file_path in file_paths:
            file_name=file_path.split("/")[-1]
            file_dirs=file_path.split("/")[:-1]
            f.write(file_name+"\t"+tag)
            for direct in file_dirs:
                f.write("\t"+direct.lower())
            f.write("\n")
write_data("../music/diegetic","diegetic")
write_data("../music/non-diegetic","non-diegetic")