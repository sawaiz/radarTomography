from . import focus_array,focus_wave,focus_chirp
if __name__=='__main__':
    focus_array.compare('wide',True)
    for variant,null in [('_rot',False),('_fine',False),('_fine',True)]:
        focus_wave.main('wide',null,variant)
        focus_chirp.run('wide',null,variant)
