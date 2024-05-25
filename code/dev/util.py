import os
import numpy as np
import pydub
import subprocess


def read_mp3(path, create_lp=True,max_minutes=10, rand_strt_pt=False, equalize=True, normalize=False):
    # passing strt_pt=-1 will generate a random starting point
    def _read_file(path,max_minutes,strt_pt=0):
        """MP3 to numpy array"""
        a_res = pydub.AudioSegment.from_mp3(path)

        # this is in ms!, only use for a
        max_pts=max_minutes*60*1000
        if len(a_res)>max_pts:
            if strt_pt==-1:
                strt_pt=np.random.randint(0,len(a_res)-max_pts)
            a_res=a_res[strt_pt:strt_pt+max_pts]

        y_res = np.array(a_res.get_array_of_samples()).astype(np.float32)
        return a_res,y_res,strt_pt

    a,y,strt_pt=_read_file(path,max_minutes,-1 if rand_strt_pt else 0)
    if create_lp:
        lp_path="../music/_fx/"+"_".join(path.split("/")[2:])
        if not os.path.isfile(lp_path):
            p=subprocess.Popen("sox \"{}\" \"{}\" lowpass 1000".format(path,lp_path),shell=True)
            print("Generating FX-Version...")
            p.wait()
            print("FX-Version generated!")
        _,y_lp,_=_read_file(lp_path,max_minutes,strt_pt)
    else:
        y_lp = None
    if a.channels == 2:
        y = y.reshape((-1, 2))
        if create_lp:
            y_lp = y_lp.reshape((-1, 2))

    if equalize:
        y=y*2500/y.std()
        if create_lp:
            y_lp=y_lp*2500/y.std()

    if normalize:
        y=y / 2**15
        if create_lp:
            y_lp=y_lp / 2**15



    return y, y_lp,{"rate":a.frame_rate,"sample_width":a.sample_width,"channels":a.channels}

