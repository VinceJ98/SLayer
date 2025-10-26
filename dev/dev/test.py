import librosa as lbr
import pydub
import time
import numpy as np
import sys


el=3
liste=[1,2,3,4]
liste.remove(3)
print(liste)
exit(0)

print("Loading...")
path="../../music/non-diegetic/Combat/Boarding.mp3"

str1=time.time()
#data_lbr,sampling_rate=lbr.load(path)
sampling_rate=3
print(sys.getsizeof(path))
#stream = lbr.stream(path,
#                        block_length=48000,
#                        frame_length=1,
#                        hop_length=1)
#str2=time.time()
strt=time.time()
stream = lbr.stream(path,
                        block_length=1,
                        frame_length=5*1024,
                        hop_length=5*1024)
print(time.time()-strt)
print(sys.getsizeof(stream))
exit(0)
#exit(0)
#str3=time.time()
#calls_per_s=lbr.get_samplerate(path)/(5*1024)
#s_per_call=str3-str2

#print(calls_per_s,s_per_call,calls_per_s*s_per_call)
data_lbr,sr=lbr.load(path,sr=None)
print(sys.getsizeof(data_lbr))
exit(0)
data_lbr=data_lbr

str2=time.time()
data_pd_seg=pydub.AudioSegment.from_mp3(path)
data_pd=np.array(data_pd_seg.get_array_of_samples())
data_pd=data_pd/np.mean(data_pd)
data_lbr=data_lbr/np.mean(data_lbr)
for i in range(len(data_lbr)):
    print(i,data_pd[i],data_lbr[i])
print(data_lbr/np.mean(data_lbr),"\n",data_pd/np.mean(data_pd))
exit(0)
str3=time.time()
data_af,sampling_rate=audiofile.read(path)
data_af=np.array(data_af[1])
str4=time.time()
print(data_lbr,"\n",data_pd)

print("Librosa: {}\nPydub: {}\nAudiofile: {}".format(str2-str1,str3-str2,str4-str3))