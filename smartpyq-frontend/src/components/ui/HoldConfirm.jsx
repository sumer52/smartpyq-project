import ProgressGlyph from './ProgressGlyph';
import {useEffect,useRef,useState} from 'react';
import {Dialog,DialogContent,DialogDescription,DialogTitle} from './dialog';
import { usePrefersReducedMotion } from '../../lib/motion';

// Pointer users hold for one second; keyboard/screen-reader activation of the
// confirm button is the conventional second confirmation step. The ref lock
// protects against duplicate requests before React has painted disabled state.
export default function HoldConfirm({action,onClose}) {
  const [holding,setHolding]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[success,setSuccess]=useState(false);
  const timer=useRef(null),locked=useRef(false),origin=useRef(null),trigger=useRef(document.activeElement);
  const reduced=usePrefersReducedMotion();
  const cancel=()=>{clearTimeout(timer.current);timer.current=null;setHolding(false);origin.current=null;};
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  const complete=async()=>{
    if(locked.current||!action)return;
    locked.current=true;cancel();setBusy(true);setError('');
    try{await action.run();setSuccess(true);await new Promise(resolve=>setTimeout(resolve,350));onClose();}
    catch{setError('The action could not be completed. Try again.');}
    finally{locked.current=false;setBusy(false);}
  };
  const start=e=>{
    if(e.button!==0||locked.current)return;
    cancel();origin.current={x:e.clientX,y:e.clientY};setHolding(true);
    e.currentTarget.setPointerCapture?.(e.pointerId);
    timer.current=setTimeout(complete,1000);
  };
  return <Dialog open={Boolean(action)} onOpenChange={open=>{if(!open&&!locked.current){cancel();onClose();}}}>
    {action&&<DialogContent hideClose className="!bg-surface-container" onCloseAutoFocus={e=>{e.preventDefault();trigger.current?.isConnected&&trigger.current.focus();}}>
      <DialogTitle>{action.title}</DialogTitle>
      <DialogDescription>{action.description}</DialogDescription>
      <p className="text-sm text-gray-300">Hold for one second to confirm, or use Enter or Space on the confirmation button.</p>
      {error&&<p role="alert" className="text-sm text-red-200">{error}</p>}
      <div className="flex flex-wrap gap-3 justify-end">
        <button type="button" className="btn btn-secondary" disabled={busy} onClick={()=>{cancel();onClose();}}>Cancel</button>
        <button type="button" className="btn btn-danger hold-confirm" disabled={busy}
          aria-label="Confirm action" aria-busy={busy} onPointerDown={start} onPointerUp={cancel} onPointerCancel={cancel} onLostPointerCapture={cancel}
          onPointerMove={e=>{if(origin.current&&Math.hypot(e.clientX-origin.current.x,e.clientY-origin.current.y)>16)cancel();}}
          onClick={e=>{if(e.detail===0)complete();}}>
          {holding&&!reduced&&<span className="hold-confirm__fill" aria-hidden="true"/>}
          <ProgressGlyph state={success?"success":busy?"busy":"idle"}/>
          <span className="relative">{success?'Done':busy?'Working…':holding?'Keep holding…':'Hold to confirm'}</span>
        </button>
      </div>
    </DialogContent>}
  </Dialog>;
}
