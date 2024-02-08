import pyaudio,pydub
import os,sys,random,time
import numpy as np
from threading import Thread
from multiprocessing import Process
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as fd
import subprocess


class AdvancedCombobox(ttk.Combobox):
	def __init__(self, parent_frame, values, selection_fct, **kwargs):
		

		self.selection_var=tk.StringVar()
		self.selection_fct=selection_fct
		self.parent_frame=parent_frame
		super().__init__(parent_frame, values=values, textvariable=self.selection_var, **kwargs)
		self.bind('<<ComboboxSelected>>', self.selection_fct_mod)
		self.bind('<Return>', self.selection_fct_mod)

	def selection_fct_mod(self,event):
		self.selection_fct(self, self.selection_var.get())
		self.last_cbb_values=self["values"]





root = tk.Tk()

root.geometry('400x200+100+100')
style= ttk.Style()

root.columnconfigure(0,weight=1)
root.rowconfigure(0,weight=1)
root.rowconfigure(1,weight=1)
style.configure('Custom.TLabelframe.Label', font=("Futura", 20))



selection_var = tk.StringVar()
def selection(event):
	print("Selected: ",selection_var.get())
box=ttk.Combobox(root,values=["Hey","Moin","Okay"],width=15,textvariable=selection_var,justify='center',state="readonly")
box.bind('<<ComboboxSelected>>', selection)
box.bind('<Return>', selection)
box.grid(column=0,row=0)

def selection2(obj,value):
	print("Selected 2: ",value)
box2=AdvancedCombobox(root,values=["Hey","Moin","Okay"], selection_fct=selection2, width=15,justify='center',state="readonly")
box2.grid(column=0,row=1)

root.mainloop()
