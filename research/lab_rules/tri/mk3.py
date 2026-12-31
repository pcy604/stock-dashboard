import sys,json,numpy as np
m=sys.argv[1];src=open('w3.py').read().split('\nbad=np')[0];sys.argv=['x',m,'0','1'];exec(src)
z=np.load(f'w3_{m}_0.npz');P3=z['P'].astype(int);n8=np.bincount(z['k'][:,0],minlength=len(P3));rs=np.array([(t[0]=='R' and t[1]==8) or (t[0]=='C' and R[t[1]][0].startswith('rs') and R[t[1]][0][:3]!='rsi') for t in IT]);hr=((P3[:,:2]>=0)&rs[np.maximum(P3[:,:2],0)]).any(1);s=(n8>=5)&~hr
np.savez_compressed(f'/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules/tri/seed_{m}.npz',P=P3[s].astype('int16'),IT=np.array(json.dumps(IT)));print(m,s.sum())
