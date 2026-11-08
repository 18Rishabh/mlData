import {useEffect,useState} from 'react';
export default function useTelegramWindow(){
 const [native,setNative]=useState(false),[sdkError,setSdkError]=useState(false);
 useEffect(()=>{
  let active=true;
  function connect(){if(!active)return;const app=window.Telegram?.WebApp;if(!app){setSdkError(true);return;}app.ready();app.expand();if(app.isVersionAtLeast?.('7.7'))app.disableVerticalSwipes?.();setNative(Boolean(app.initData));}
  if(window.Telegram?.WebApp)connect();
  else{const script=document.createElement('script');script.src='https://telegram.org/js/telegram-web-app.js';script.async=true;script.referrerPolicy='no-referrer';script.onload=connect;script.onerror=()=>{if(active)setSdkError(true);};document.head.append(script);}
  return()=>{active=false;};
 },[]);
 return {native,sdkError};
}
