import {useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
export function useReferenceLevels(){
 const [state,setState]=useState(null),[error,setError]=useState('');
 useEffect(()=>{
  let active=true,timer,controller;
  async function refresh(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),20000);
   try{const data=await fetch(API+'/api/v1/reference-levels',{signal:controller.signal}).then(readJson);if(active){setState(data);setError('');}}
   catch{if(active)setError('Reference feed unavailable. Any displayed level is from an earlier response.');}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(refresh,60000);}
  }
  refresh();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[]);
 return {state,error};
}
