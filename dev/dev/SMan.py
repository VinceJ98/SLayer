import pygame.mixer as mixer
import time
from pysndfx import AudioEffectsChain
from threading import Thread
import os
import subprocess

total_channels=0
#max_channels=8

def get_fx_file(path):
	return "../music/_fx/"+path.split("/")[-1][:-4]+"_fx.mp3"

def generate_lowpass(path):
	out_path="../music/_fx/"+path.split("/")[-1]
	out_path=out_path[:-4]+"_fx.mp3"
	if not os.path.isfile(out_path):
	    p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(path,out_path),shell=True)
	    print("Generating FX-Version...")
	    p.wait()
	    print("FX-Version generated!")
	
		


class SoundSlot:
	def __init__(self,file,fade_times=(2,2),autostart=True):
		global total_channels#, max_channels
		if not mixer.get_init():
			mixer.init()
			mixer.set_num_channels(total_channels)
		if mixer.get_num_channels()==total_channels:
			#if total_channels==max_channels:
			#	raise Exception("Maximum number of Channels reached!")
			mixer.set_num_channels(total_channels+2)
			total_channels+=2
		generate_lowpass(file)
		self.s=mixer.Sound(file)
		self.s_fx=mixer.Sound(get_fx_file(file))
		self.playing=False
		self.fade_time,self.fade_time_fx=fade_times

		self.ch   =self.s.play   (loops=-1)
		self.ch_fx=self.s_fx.play(loops=-1)
		self.ch.set_volume(0.0)
		self.ch_fx.set_volume(0.0)
		self.ch.pause()
		self.ch_fx.pause()
		self.fx=False
		self.busy=False

		if autostart:
			self.toggle()
	
	def _pause(self):
		self.playing=False
		self.blend_volumes((0.0,0.0),self.fade_time,pause_at_end=True)
	def _unpause(self):
		self.playing=True
		self.ch.unpause()
		self.ch_fx.unpause()
		self.blend_volumes((1.0 if not self.fx else 0.0,1.0 if self.fx else 0.0),self.fade_time)

	def toggle(self):
		if not self.busy:
			if self.playing:
				self._pause()
			else:
				self._unpause()

	def _un_fx(self):
		self.fx=False
		if self.playing:
			self.blend_volumes((1.0 ,0.0),self.fade_time_fx)
	def _fx(self):
		self.fx=True
		if self.playing:
			self.blend_volumes((0.0 ,1.0),self.fade_time_fx)

	def toggle_fx(self):
		if not self.busy:
			if self.fx:
				self._un_fx()
			else:
				self._fx()

	# directly modifies volume of the sound to leave blending to the channel!
	def set_volume(self,vol):
		self.s.set_volume(vol)
		self.s_fx.set_volume(vol)

	def destroy(self):
		# wait till all threads are done
		while self.busy:
			time.sleep(0.1)
		self.ch.stop()
		self.ch_fx.stop()
		self.s.stop()
		self.s_fx.stop()

	# should only get 1 and 0 for targets as other volume adjustments are handled
	# by modifying the sound-volume directly
	def blend_volumes(self,target_tuple,t,pause_at_end=False):
		def blend_task(obj,target_tuple,t,pause_at_end):
			obj.busy=True
			tVol,tVol_fx=target_tuple
			vol,vol_fx=(obj.ch.get_volume(),obj.ch_fx.get_volume())
			dVol=tVol-vol
			dVol_fx=tVol_fx-vol_fx

			fade_steps=int(t/0.1)

			for i in range(fade_steps+1):
				obj.ch.set_volume(vol+dVol*i/fade_steps)
				obj.ch_fx.set_volume(vol_fx+dVol_fx*i/fade_steps)
				time.sleep(0.1)
			if pause_at_end:
				obj.ch.pause()
				obj.ch_fx.pause()
			obj.busy=False

		if not self.busy:
			thr = Thread(target=blend_task,args=(self,target_tuple,t,pause_at_end))
			thr.start()


if __name__=="__main__":
	s1=SoundSlot("../music/goodToYou.wav")

	#return
	time.sleep(2)
	print("toggling fx")
	s1.toggle_fx()
	time.sleep(1)
	s1.set_volume(0.1)
	print("lowering volume")
	time.sleep(1)
	print("toggling fx")
	s1.toggle_fx()
	time.sleep(2)
	print("pausing")
	s1.toggle()
	time.sleep(1)
	print("resuming")
	s1.toggle()
	time.sleep(2)
	s1.toggle()
	print("finished")


