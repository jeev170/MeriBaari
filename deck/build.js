const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "MeriBaari - GHCI 27 Hackathon";
const NAVY="0F1B2D", CARD="18283F", AMBER="FFD166", BLUE="4CC9F0", GREEN="3DDC97", INK="1B2A3F", MUTE="5B6B82", LIGHT="F4F7FB", WHITE="FFFFFF";
const HF="Cambria", BF="Calibri";

function title(s, t, dark){ s.addText(t,{x:0.7,y:0.45,w:11.9,h:0.9,fontFace:HF,fontSize:36,bold:true,color:dark?WHITE:NAVY,margin:0,isTextBox:true}); }
function light(){ const s=pres.addSlide(); s.background={color:LIGHT}; return s; }
function dark(){ const s=pres.addSlide(); s.background={color:NAVY}; return s; }
function card(s,x,y,w,h,head,body,accent){
  s.addShape(pres.ShapeType.roundRect,{x,y,w,h,fill:{color:WHITE},rectRadius:0.15,shadow:{type:"outer",color:"000000",opacity:0.12,blur:8,offset:2,angle:90}});
  s.addShape(pres.ShapeType.ellipse,{x:x+0.3,y:y+0.3,w:0.6,h:0.6,fill:{color:accent||AMBER}});
  s.addText(head,{x:x+1.05,y:y+0.28,w:w-1.3,h:0.65,fontFace:HF,fontSize:20,bold:true,color:NAVY,margin:0,valign:"middle",isTextBox:true});
  s.addText(body,{x:x+0.3,y:y+1.1,w:w-0.6,h:h-1.3,fontFace:BF,fontSize:18,color:INK,margin:0,valign:"top",isTextBox:true});
}

// 1 Title
let s=dark();
s.addText("MeriBaari",{x:0.8,y:2.0,w:11.5,h:1.4,fontFace:HF,fontSize:72,bold:true,color:AMBER,margin:0,isTextBox:true});
s.addText("Every learner deserves a turn to speak",{x:0.8,y:3.5,w:11.5,h:0.8,fontFace:HF,fontSize:34,color:WHITE,margin:0,isTextBox:true});
s.addText("Personalised speech recognition and Hold My Turn for students with dysarthria",{x:0.8,y:4.4,w:11.5,h:0.6,fontFace:BF,fontSize:20,color:"B8C7DD",margin:0,isTextBox:true});
s.addText("GHCI 27 Hackathon  |  Problem Statement 2: Accessible Learning",{x:0.8,y:6.5,w:11.5,h:0.4,fontFace:BF,fontSize:14,color:"B8C7DD",margin:0,isTextBox:true});
s.addNotes("Open with the story: a student knows the answer, nobody understands her speech, and the lesson moves on.");

// 2 Problem
s=light(); title(s,"She knows the answer. The class moves on.");
card(s,0.7,1.7,3.8,4.6,"Not understood","General speech tools are trained on typical speech. For people with dysarthria, including many with cerebral palsy, they often misread words.",AMBER);
card(s,4.77,1.7,3.8,4.6,"Hard to type","Motor difficulties can make typing slow or impossible, so voice is her main way to answer or ask a doubt.",BLUE);
card(s,8.84,1.7,3.8,4.6,"Not given time","Even a correct transcript arrives late. By the time she answers, another student already has.",GREEN);
s.addNotes("Difficulty being understood is not difficulty learning.");

// 3 Solution flow
s=light(); title(s,"How MeriBaari works");
const steps=[["1  Teach it","Short recordings, including lesson vocabulary, adapt a model to her voice."],["2  Speak","She hears the question and answers by voice."],["3  Confirm","The app shows what it understood. One large tap approves or rejects."],["4  Be heard","The confirmed sentence is read aloud or saved as her answer."]];
steps.forEach((st,i)=>{const x=0.7+i*3.1;
  s.addShape(pres.ShapeType.roundRect,{x,y:1.9,w:2.85,h:3.6,fill:{color:NAVY},rectRadius:0.15});
  s.addText(st[0],{x:x+0.25,y:2.1,w:2.4,h:0.7,fontFace:HF,fontSize:24,bold:true,color:AMBER,margin:0,isTextBox:true});
  s.addText(st[1],{x:x+0.25,y:2.95,w:2.4,h:2.3,fontFace:BF,fontSize:20,color:WHITE,margin:0,valign:"top",isTextBox:true});});
s.addText("Nothing is spoken or saved until the student confirms. MeriBaari never completes or improves her answer.",{x:0.7,y:5.9,w:11.9,h:0.7,fontFace:BF,fontSize:18,italic:true,color:MUTE,margin:0,isTextBox:true});

// 4 Hold My Turn
s=dark(); title(s,"Innovation: Hold My Turn",true);
s.addText("Being understood is not enough if nobody waits.",{x:0.7,y:1.6,w:11.9,h:0.7,fontFace:HF,fontSize:28,italic:true,color:AMBER,margin:0,isTextBox:true});
s.addText([
 {text:"One large tap tells the teacher: \"Asha has something to say.\"",options:{bullet:true,breakLine:true}},
 {text:"The teacher holds her turn while she speaks, checks and confirms.",options:{bullet:true,breakLine:true}},
 {text:"Shown only to the teacher, not the whole class.",options:{bullet:true,breakLine:true}},
 {text:"Working in the prototype. Usefulness still to be tested with learners.",options:{bullet:true}}],
 {x:0.7,y:2.7,w:11.9,h:3.2,fontFace:BF,fontSize:22,color:WHITE,paraSpaceAfter:12,margin:0,valign:"top",isTextBox:true});
s.addText("Personalised speech tools exist. We focus on classroom participation: being understood AND getting the chance to be heard.",{x:0.7,y:6.1,w:11.9,h:0.8,fontFace:BF,fontSize:16,color:"B8C7DD",margin:0,isTextBox:true});

// 5 Architecture
s=light(); title(s,"System architecture");
function box(x,y,w,h,t,sub,c){ s.addShape(pres.ShapeType.roundRect,{x,y,w,h,fill:{color:c},rectRadius:0.12});
  s.addText([{text:t,options:{bold:true,fontSize:17,breakLine:true}},{text:sub,options:{fontSize:13}}],{x:x+0.1,y:y+0.1,w:w-0.2,h:h-0.2,fontFace:BF,color:c===AMBER?NAVY:WHITE,align:"center",valign:"middle",margin:0,isTextBox:true});}
box(0.7,1.8,2.9,1.3,"Student screen","Large buttons, mic, read-aloud (browser)",NAVY);
box(0.7,4.2,2.9,1.3,"Teacher screen","Live turn alert, confirmed answers",NAVY);
box(4.5,2.9,3.2,1.9,"FastAPI server","/transcribe  /hold  /confirm\nLive updates (server-sent events)","1C7293");
box(8.6,1.8,4.0,1.3,"Whisper + LoRA adapter","Per-student personalised model, n-best candidates","0B6E4F");
box(8.6,4.2,4.0,1.3,"Training and evaluation","TORGO manifest, LoRA fine-tune, WER report","8A4F00");
[[3.6,2.45,4.5,3.4,false],[3.6,4.85,4.5,4.3,true],[7.7,3.4,8.6,2.45,true],[7.7,4.3,8.6,4.85,false]].forEach(a=>s.addShape(pres.ShapeType.line,{x:Math.min(a[0],a[2]),y:Math.min(a[1],a[3]),w:Math.abs(a[2]-a[0]),h:Math.abs(a[3]-a[1]),flipV:a[4],line:{color:MUTE,width:2}}));
s.addText("Runs on a laptop or school computer. A scripted demo mode is clearly labelled and is not real recognition.",{x:0.7,y:6.1,w:11.9,h:0.6,fontFace:BF,fontSize:15,italic:true,color:MUTE,margin:0,isTextBox:true});

// 6 GenAI + data
s=light(); title(s,"GenAI components and data");
card(s,0.7,1.7,5.9,4.6,"GenAI used","Whisper (generative speech model) fine-tuned per speaker with LoRA, so only a small adapter is trained.\n\nA language model writes practice sentences from a chapter so students record the subject terms they need.\n\nBeam search returns several candidates; the student chooses.",AMBER);
card(s,6.8,1.7,5.8,4.6,"Data and processing","TORGO: public dysarthric speech database (English), used under its non-commercial research terms.\n\nSplit by prompt text, so test sentences are never in training.\n\nWe vary training size (25 to 200 utterances) to find how little audio is enough.",BLUE);

// 7 Evaluation
s=light(); title(s,"How we measure it");
s.addText([
 {text:"General Whisper vs personalised Whisper on held-out sentences",options:{bullet:true,breakLine:true}},
 {text:"Word error rate across severity levels",options:{bullet:true,breakLine:true}},
 {text:"How much training audio is needed",options:{bullet:true,breakLine:true}},
 {text:"App metrics: attempts and time per answer",options:{bullet:true,breakLine:true}},
 {text:"We report failures as well as successes",options:{bullet:true}}],
 {x:0.7,y:1.7,w:5.6,h:4.2,fontFace:BF,fontSize:20,color:INK,paraSpaceAfter:12,margin:0,valign:"top",isTextBox:true});
s.addShape(pres.ShapeType.roundRect,{x:6.7,y:1.7,w:5.9,h:4.2,fill:{color:WHITE},line:{color:"C7D2E2",width:1.5,dashType:"dash"},rectRadius:0.15});
s.addText("[INSERT wer_curve.png AND YOUR REAL NUMBERS HERE]\nProduced by the Colab notebook. Do not submit this slide with the placeholder.",{x:6.9,y:2.4,w:5.5,h:2.8,fontFace:BF,fontSize:18,color:"B03A2E",align:"center",valign:"middle",margin:0,isTextBox:true});
s.addText("These results measure recognition on a public English dataset, not classroom learning.",{x:0.7,y:6.2,w:11.9,h:0.5,fontFace:BF,fontSize:15,italic:true,color:MUTE,margin:0,isTextBox:true});

// 8 Responsible AI
s=light(); title(s,"Responsible AI and privacy");
card(s,0.7,1.7,3.8,4.6,"Her words only","The model never completes, corrects or improves an answer. If unsure it offers choices or asks again.",AMBER);
card(s,4.77,1.7,3.8,4.6,"Voice is sensitive","Dataset terms followed. Any learner pilot needs consent (guardians for minors) and deletion on request.",BLUE);
card(s,8.84,1.7,3.8,4.6,"A learning aid","Not a diagnostic or therapy tool. Teacher alert is private to the teacher.",GREEN);

// 9 Scale
s=light(); title(s,"Scale and real-world application");
s.addText([
 {text:"Next: pilot with learners, a special school or therapist, with consent",options:{bullet:true,breakLine:true}},
 {text:"Indian English and Hindi speech, each needing suitable data and testing",options:{bullet:true,breakLine:true}},
 {text:"College students and adult learners",options:{bullet:true,breakLine:true}},
 {text:"Adopters: schools, inclusive-education programmes, learning platforms",options:{bullet:true,breakLine:true}},
 {text:"Each new learner needs their own recordings: small adapters keep this light",options:{bullet:true}}],
 {x:0.7,y:1.7,w:11.9,h:4.4,fontFace:BF,fontSize:22,color:INK,paraSpaceAfter:14,margin:0,valign:"top",isTextBox:true});

// 10 Close
s=dark();
s.addText("When a student has something to say,\nthe classroom should wait, listen and understand.",{x:0.8,y:2.2,w:11.7,h:2.2,fontFace:HF,fontSize:40,bold:true,color:WHITE,margin:0,isTextBox:true});
s.addText("MeriBaari",{x:0.8,y:4.8,w:11.7,h:0.8,fontFace:HF,fontSize:32,color:AMBER,margin:0,isTextBox:true});
s.addText("Team: [add names]   |   Code: [add GitHub link]",{x:0.8,y:5.8,w:11.7,h:0.5,fontFace:BF,fontSize:16,color:"B8C7DD",margin:0,isTextBox:true});

pres.writeFile({fileName:"MeriBaari_Deck.pptx"}).then(()=>console.log("written"));
