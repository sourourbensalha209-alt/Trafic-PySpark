"""Producteur CSV : rejouer les données historiques en accéléré (comme le TP)."""
import argparse, time
from streaming import deposit,replay_rows,INPUT
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--interval",type=float,default=5)
    p.add_argument("--batch-size",type=int,default=24)
    a=p.parse_args()
    if a.interval<0 or a.batch_size<1: p.error("Intervalle >= 0 et batch-size >= 1")
    header,rows=replay_rows()
    for i in range(0,len(rows),a.batch_size):
        deposit(rows[i:i+a.batch_size],header,i//a.batch_size)
        print("CSV déposé:",INPUT/f"traffic_{i//a.batch_size:04d}.csv",flush=True)
        if i+a.batch_size<len(rows): time.sleep(a.interval)
