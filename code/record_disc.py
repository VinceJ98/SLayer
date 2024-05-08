import numpy as np
from util import read_mp3,bezier
import librosa

# idea: minimum time to loop -> if a song in playlist is shorter than this loop and only skip after min. time has been reached

class Song:
	def __init__(self, song_file, max_minutes=10, has_lp=True):
		self.song_file=song_file
		self.max_minutes=max_minutes
		self.has_lp=has_lp

		self.data=None
		self.data_lp=None
		self.info=None


	def load(blocking=False):
		# only load if no data exists yet
		if self.data!=None:
			return

		self.needle=0
		self.volume=1.0
		self.volume_force=0.0
		self.lp_blend=0.0
		self.lp_blend_force=0.0

		def load_task(obj):
		    obj.stream = lbr.stream(path,
                        block_length=1,
                        frame_length=5*1024,
                        hop_length=5*1024)
		    #data,data_lp,info=read_mp3(song_file,obj.has_lp,obj.max_minutes,True)
		    #obj.data=data
		    #obj.data_lp=data_lp
		    #obj.info=info

		thr = Thread(target=load_task,args=(self,))
		thr.start()
		if blocking:
		    thr.join()

	def unload(fadeout_time=2,blocking=False):
		if self.data==None:
			return

		def unload_task(obj,fadeout_time):
			while obj.volume>0.0:
				obj.volume_force=-fadeout_time
				time.sleep(0.1)

			obj.data=None
			obj.data_lp=None
			obj.info=None

		thr = Thread(target=unload_task,args=(self,fadeout_time))
		thr.start()
		if blocking:
		    thr.join()

	def play(fade_time=2):
		if self.data!=None:
			self.volume_force=fade_time
	def pause(fade_time=2):
		if self.data!=None:
			self.volume_force=-fade_time
	# will set this value even if 
	def activate_lp(fade_time=2):
		if self.data_lp!=None:
			self.lp_blend_force=fade_time
		else:
			self.lp_blend=1.0
	def deactivate_lp(fade_time=2):
		if self.data_lp!=None:
			self.lp_blend_force=-fade_time
		else:
			self.lp_blend=0.0

	def get_next_chunk(chunk_size):
		if self.data==None:
			return np.zeros((chunk_size,2),dtype=np.float32)
		if self.has_lp:
			ret=(1-bezier(self.lp_blend))*self.data[self.needle:min(self.needle+chunk_size,len(self.data))]+bezier(self.lp_blend)*self.data_lp[self.needle:min(self.needle+chunk_size,len(self.data))]
		else:
			ret=self.data[self.needle:min(self.needle+chunk_size,len(self.data))]
		# if we are at the end reset needle to zero and ensure chunk_size is returned
		if self.needle+chunk_size>len(self.data):
			ret=np.pad(ret,(0, chunk_size+self.needle-len(self.data)))
			self.needle=0
		else:
			self.needle+=chunk_size
		return self.volume*ret


class Record_Disc:
	def __init__(self, songs, fade_times):
		self.songs=songs
		self.volume=0.0
		self.fade_time_volume,self.fade_time_lp,self.fade_time_crossfade=fade_times

		self.current_song=0
		self.n_songs=len(songs)
		# load first song
		self.songs[self.current_song].load()

		# load songs before and after the current song in case we are asked to skip forward/backward
		# (if there is less than three songs on the record no additional load will be performed)
		if self.n_songs==1:
			self.n_songs+=1
			self.songs.append(songs[0])
			self.songs[1].append(Song(songs[0].song_file,songs[0].max_minutes,songs[0].has_lp))
			self.songs[1].load()
		self.songs[(self.current_song+1)%len(self.songs)].load()
		self.songs[(self.current_song-1)%len(self.songs)].load()

	def unload(self):
		for song in self.songs:
			song.unload(self.fade_times_volume)

	def get_current_song(self):

	def get_next_chunk(self,chunk_size):
		current_song=self.songs[self.current_song]

		if len(current_song.data)-(current_song.needle+chunk_size)<self.fade_time_crossfade*current_song.info["rate"]:
			self.skip_forward()

		data=current_song.get_next_chunk(chunk_size)
		data+=self.songs[self.current_song]

		return (self.volume*data).astype(np.int16)

	def skip_forward(self):
		# pause current song
		self.sounds[self.current_song].pause()
		self.current_song=(self.current_song+1)%len(self.songs)
		self.sounds[self.current_song].play()
		if self.n_songs>3:

		return

	def skip_backward(self):
		return

	def play(self):
		self.songs[self.current_song].play(self.fade_time_volume)
	def pause(self):
		self.songs[self.current_song].pause(self.fade_time_volume)
	def activate_lp(self):
		return
	def deactivate_lp(self):
		return

