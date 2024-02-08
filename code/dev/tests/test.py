# Import the package and create an audio effects chain function.
from pysndfx import AudioEffectsChain

fx = (
    AudioEffectsChain()
    .lowpass(1000)
)

infile = 'thunderstorm'
outfile = '{}_lowpass.wav'.format(infile)

# Apply phaser and reverb directly to an audio file.
fx(infile+".wav", outfile)
