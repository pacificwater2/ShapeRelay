"""Independent torque-driven A/B test with a frozen pose and four-state compliant joint."""
from transmission import test_impulse,RATIOS
from motion import D
import numpy as np
import tkinter as tk
import os,time
BG='#10171e';PANEL='#1a252f';INK='#eef5fb';DIM='#a7bdca';GOLD='#ffc16e';GREEN='#5be4ca'
def bench(app):
    if getattr(app,'trial',None) and app.trial.winfo_exists():
        app.trial.destroy()
    win=app.trial=tk.Toplevel(app.w)
    win.title('ShapeRelay   /   传动试验   ·   单轴双惯量')
    win.configure(bg=BG)
    win.bind('<F12>',lambda e:app.interlock('急停'))
    j=app.selected-1
    q=app.sim.q.copy()
    held=app.sim.held
    font=('Microsoft YaHei UI',11)
    def label(msg,color=INK):
        tk.Label(win,text=msg,font=font,bg=BG,fg=color).pack(anchor='w',padx=20,pady=3)
    label('J%d    /    双惯量试验      ·      总比 %g ∶ 1      ·      冻结姿态 %+.2f°      ·      %s'%(j+1,RATIOS[j],q[j],'夹持工件' if held else '空载'),GREEN)
    label('保持其余关节固定，输入一对正负半正弦力矩。试验参数为假设值，结果不回写工作站。',DIM)
    row=tk.Frame(win,bg=BG);row.pack(fill='x',padx=16)
    def scale(title,low,high,step,v):
        t=tk.Scale(row,label=title,from_=low,to=high,resolution=step,orient='horizontal',length=212,
                   bg=BG,fg=INK,highlightthickness=0,troughcolor=PANEL,activebackground=GREEN,font=font)
        t.set(v);t.pack(side='left',padx=6)
        return t
    gap=scale('总齿隙  /  角分',0,18,.5,4)
    stiffness=scale('扭转刚度  /  倍',.25,2,.25,1)
    cv=tk.Canvas(win,width=820,height=385,bg=BG,highlightthickness=0)
    cv.pack(padx=10)
    info=tk.StringVar()
    tk.Label(win,textvariable=info,bg=BG,fg=INK,font=font).pack(anchor='w',padx=20,pady=5)
    label('青色为零齿隙基线，金色为所选齿隙。灰色区域表示空程。所有角度均已折算到关节端。',DIM)
    def plot(y,base,trial,title,unit,shade=0):
        limit=max(abs(base).max(),abs(trial).max(),shade,1e-7)*1.1
        cv.create_rectangle(10,y,810,y+182,fill=PANEL,width=0)
        cv.create_text(25,y+17,text=title+'  /  '+unit,anchor='w',fill=INK,font=font)
        mid=y+96
        if shade:cv.create_rectangle(90,mid-58*shade/limit,790,mid+58*shade/limit,fill='#34434f',width=0)
        for k in (-1,0,1):
            yy=mid-k*58
            cv.create_line(90,yy,790,yy,fill='#475563')
            cv.create_text(81,yy,text=f'{limit*k:.2f}',anchor='e',fill=DIM)
        for k in range(7):
            x=90+k*700/6
            cv.create_line(x,mid-58,x,mid+58,fill='#3b4b57')
            cv.create_text(x,y+168,text=str(k*100)+(' ms' if k==6 else ''),fill=DIM)
        for vals,col in [(base,GREEN),(trial,GOLD)]:
            points=np.column_stack((np.linspace(90,790,len(vals)),mid-58*vals/limit))[::6]
            cv.create_line(*points.ravel().tolist(),fill=col,width=2)
    def run():
        g,k=gap.get(),stiffness.get()
        a=test_impulse(q,held,j,0,k)
        b=test_impulse(q,held,j,g,k)
        win.traces=(a,b,g,k)
        cv.delete('all')
        plot(4,a[:,7],b[:,7],'折算电机角与负载角之差','角分',g/2)
        plot(196,a[:,5],b[:,5],'传递力矩','N·m')
        info.set('峰值力矩     零齿隙 %.3f N·m      当前 %.3f N·m       |       最大相对角 %.3f 角分'%(
             abs(a[:,5]).max(),abs(b[:,5]).max(),abs(b[:,7]).max()))
    def export():
        a,b,g,k=win.traces
        f=D/'logs'/('transmission-J%d-%d.csv'%(j+1,time.time_ns()))
        names='time_s,motor_rad,load_rad,motor_rad_s,load_rad_s,transmitted_Nm,motor_Nm,error_arcmin,energy_J,input_W'
        np.savetxt(f,np.c_[b,a[:,5],a[:,7],np.full(len(b),g),np.full(len(b),k)],delimiter=',',comments='',
                   header=names+',zero_gap_Nm,zero_gap_arcmin,lash_arcmin,k_factor')
        info.set('已保存到 '+str(f))
    def button(t,fn,bg):
        tk.Button(row,text=t,command=fn,font=font,bg=bg,fg=BG,relief='flat',padx=12,pady=6).pack(side='left',padx=8)
    button('重新计算',run,GREEN);button('导出 CSV',export,GOLD)
    win.run_trial=run
    run()
