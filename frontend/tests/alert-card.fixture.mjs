export const levelAlert={id:'level-sensex-example',symbol:'SENSEX',kind:'LEVEL WATCH',observed_at:'2026-11-04T15:30:00+05:30',delivery:'dashboard',
 message:'5m DEMA10: CLOSED ABOVE at 77263.98; 5m DEMA20: CLOSED ABOVE at 77272.23; 5m DEMA50: CLOSED ABOVE at 77253.04; 15m DEMA10: FAILED BREAK BELOW at 77275.66; 15m DEMA20: FAILED BREAK BELOW at 77274.00',
 level_watch:{close:77301.4,events:[
 {minutes:5,name:'DEMA10',state:'CLOSED ABOVE',price:77263.98},
 {minutes:5,name:'DEMA20',state:'CLOSED ABOVE',price:77272.23},
 {minutes:5,name:'DEMA50',state:'CLOSED ABOVE',price:77253.04},
 {minutes:15,name:'DEMA10',state:'FAILED BREAK BELOW',price:77275.66},
 {minutes:15,name:'DEMA20',state:'FAILED BREAK BELOW',price:77274}],
 support:[{name:'Previous-day high',price:76917.85}],resistance:[{name:'Opening-range high',price:77384.89}]},
 buying_watch:{signal:'WAIT',reasons:['5m close and DEMA10/20/50 are mixed; no directional combination.']}};
