
let archive = null;
let currentRoom = null;

const q = (s)=>document.querySelector(s);
const roomsUl = q("#roomList");
const messagesDiv = q("#messages");
const providerSel = q("#provider");
const apiKeyInp = q("#apiKey");
const saveBtn = q("#saveSettings");
const addRoomBtn = q("#addRoom");
const input = q("#input");
const sendBtn = q("#send");
const speakBtn = q("#speak");
const nouraToggle = q("#nouraModeToggle");
const voiceBtn = q("#voiceBtn");

function rtlFix(s){ return s.replace(/\n/g, "\n"); } // placeholder for future bidi fixes

async function loadArchive(){
  const r = await fetch("/api/archive");
  archive = await r.json();
  providerSel.value = archive.settings?.provider || "offline";
  apiKeyInp.value = archive.settings?.openrouter_key || "";
  nouraToggle.checked = !!archive.settings?.noura_mode;
  renderRooms();
  if (archive.rooms?.length){
    selectRoom(archive.rooms[0].id);
  }
}

function renderRooms(){
  roomsUl.innerHTML = "";
  (archive.rooms||[]).forEach(r=>{
    const li = document.createElement("li");
    li.textContent = r.title;
    li.dataset.id = r.id;
    if(currentRoom && currentRoom.id===r.id) li.classList.add("active");
    li.addEventListener("click", ()=>selectRoom(r.id));
    roomsUl.appendChild(li);
  });
}

function renderMessages(){
  messagesDiv.innerHTML = "";
  (currentRoom.messages||[]).forEach(m=>{
        const div = document.createElement("div");
        div.className = "msg " + (m.role==="user"?"user":"noura");
        div.textContent = rtlFix(m.text);
        messagesDiv.appendChild(div);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
  });
}

function selectRoom(id){
  currentRoom = archive.rooms.find(r=>r.id===id);
  renderRooms();
  renderMessages();
}

saveBtn.onclick = async ()=>{
  archive.settings = archive.settings || {};
  archive.settings.provider = providerSel.value;
  archive.settings.openrouter_key = apiKeyInp.value.trim();
  await fetch("/api/save",{method:"POST",headers:{'Content-Type':'application/json'},body:JSON.stringify({archive})});
  alert("تم حفظ الإعدادات ✅");
};

addRoomBtn.onclick = async ()=>{
  const name = prompt("اسم الغرفة؟");
  if(!name) return;
  const id = name.replace(/\s+/g,'_');
  archive.rooms.push({id, title:name, messages:[]});
  await fetch("/api/save",{method:"POST",headers:{'Content-Type':'application/json'},body:JSON.stringify({archive})});
  renderRooms();
};

async function send(){
  const text = input.value.trim();
  if(!text || !currentRoom) return;
  // render immediate
  currentRoom.messages.push({role:"user", text});
  renderMessages();
  input.value = "";
  const settings = {
    provider: providerSel.value,
    openrouter_key: apiKeyInp.value.trim(),
    noura_mode: nouraToggle.checked
  };
  const r = await fetch("/api/chat",{method:"POST", headers:{'Content-Type':'application/json'}, body:JSON.stringify({room_id: currentRoom.id, message: text, settings})});
  const data = await r.json();
  // push reply
  currentRoom.messages.push({role:"noura", text: data.reply});
  renderMessages();
}

sendBtn.onclick = send;
input.addEventListener("keydown", (e)=>{ if(e.key==="Enter") send(); });

speakBtn.onclick = ()=>{
  const last = [...messagesDiv.querySelectorAll(".msg.noura")].pop();
  if(!last) return;
  const utter = new SpeechSynthesisUtterance(last.textContent);
  utter.lang = "ar-SA";
  utter.rate = 1;
  window.speechSynthesis.speak(utter);
};

voiceBtn.onclick = ()=>{
  if (!("webkitSpeechRecognition" in window)) {
    alert("التعرّف على الكلام غير مدعوم في هذا المتصفح.");
    return;
  }
  const rec = new webkitSpeechRecognition();
  rec.lang = "ar-SA";
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.onresult = (e)=>{
    input.value = e.results[0][0].transcript;
  };
  rec.start();
};

nouraToggle.addEventListener("change", async ()=>{
  if(nouraToggle.checked){
    const phrase = prompt("اكتب كلمة السر لتفعيل Noura Mode:", "noura");
    const r = await fetch("/api/noura_mode",{method:"POST",headers:{'Content-Type':'application/json'}, body:JSON.stringify({phrase})});
    const data = await r.json();
    if(!data.ok){
      nouraToggle.checked = false;
      alert("كلمة السر غلط.");
    } else {
      alert("تم تفعيل Noura Mode 💎");
    }
  }
});

window.addEventListener("load", loadArchive);
