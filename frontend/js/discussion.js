/* ==========================================================================
   Prostuti — 3–4 Person Group Discussion Engine
   Supports Text, Image Upload + Lightbox, Video Upload + Player, PDFs,
   Interactive MCQ Polls, Reactions, Replies & Multi-Member Perspective Switching
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const P = window.PROSTUTI;
  if (!P) return;

  P.initAppShell('discussion');

  const params = new URLSearchParams(window.location.search);
  let activeRoomId = params.get('room') || (P.state.rooms[0] && P.state.rooms[0].id);
  let activeSenderId = null;
  let replyingTo = null;
  let stagedMedia = null; // { type: 'image'|'video'|'file', url, name, size }
  let roomFilter = '';

  const avatarColors = ['', 'purple', 'pink', 'green', 'orange'];

  function applyRoom(room) {
    const i=P.state.rooms.findIndex(r=>r.id===room.id);
    if(i<0) P.state.rooms.unshift(room); else P.state.rooms[i]=room;
    activeRoomId=room.id;activeSenderId=P.state.user.id;renderAll();
  }

  function getActiveRoom() {
    return P.state.rooms.find(r => r.id === activeRoomId) || P.state.rooms[0];
  }

  function formatNowTime() {
    const d = new Date();
    let h = d.getHours();
    const m = String(d.getMinutes()).padStart(2, '0');
    const ampm = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    return `${P.toBnNum(h)}:${P.toBnNum(m)} ${ampm}`;
  }

  function renderRoomsList() {
    const container = document.getElementById('roomsListContainer');
    const q = roomFilter.toLowerCase();
    const rooms = P.state.rooms.filter(r =>
      !q || r.name.toLowerCase().includes(q) || r.subject.toLowerCase().includes(q)
    );

    container.innerHTML = rooms.map(r => {
      const last = r.messages[r.messages.length - 1];
      const preview = last
        ? (last.mediaType === 'image' ? '🖼 ছবি পাঠিয়েছে' : last.mediaType === 'video' ? '🎬 ভিডিও পাঠিয়েছে' : last.file ? `📄 ${last.file.name}` : last.text)
        : 'আলোচনা শুরু করুন...';
      return `
        <button type="button" class="room-item ${r.id === activeRoomId ? 'active' : ''}" data-select-room="${r.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;width:100%;">
            <strong style="font-size:0.9rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.name}</strong>
            <span class="pill" style="font-size:0.7rem;padding:2px 7px;">${P.toBnNum(r.members.length)}/${P.toBnNum(r.maxMembers)}</span>
          </div>
          <div class="muted" style="font-size:0.78rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;width:100%;">${preview}</div>
          <div class="room-meta">
            <span>${r.subject}</span>
            <span>${last ? last.time : ''}</span>
          </div>
        </button>
      `;
    }).join('');

    container.querySelectorAll('[data-select-room]').forEach(btn => {
      btn.addEventListener('click', () => {
        activeRoomId = btn.dataset.selectRoom;
        activeSenderId = null;
        replyingTo = null;
        clearStagedMedia();
        renderAll();
      });
    });
  }

  function renderRoomHeaderAndInfo() {
    const room = getActiveRoom();
    if (!room) {
      document.getElementById("activeRoomTitle").textContent="Create or join a study group";
      document.getElementById("activeRoomMeta").textContent="No rooms yet";
      document.getElementById("addMemberBox").style.display="none";
      return;
    }
    if (!activeSenderId || !room.members.some(m => m.id === activeSenderId)) {
      const me = room.members.find(m => m.isMe) || room.members[0];
      activeSenderId = me.id;
    }

    document.getElementById('activeRoomTitle').textContent = room.name;
    const onlineCount = room.members.filter(m => m.online).length;
    document.getElementById('activeRoomMeta').textContent =
      `${room.subject} · ${P.toBnNum(room.members.length)}/${P.toBnNum(room.maxMembers)} জন সদস্য · ${P.toBnNum(onlineCount)} জন অনলাইন`;

    document.getElementById('activeRoomAvatars').innerHTML = room.members.map(m => `
      <span class="avatar avatar-sm ${m.color}" title="${m.name}">${m.avatar}</span>
    `).join('');

    // Perspective switcher dropdown (allows testing 3-4 person discussion live)
    const senderSel = document.getElementById('senderPerspectiveSelect');
    senderSel.disabled=true;
    senderSel.innerHTML = room.members.filter(m=>m.isMe).map(m => `
      <option value="${m.id}" ${m.id === activeSenderId ? 'selected' : ''}>${m.name}${m.isMe ? ' (আপনি)' : ''}</option>
    `).join('');

    // Right pane: Members list
    document.getElementById('memberCapacityBadge').textContent = `${P.toBnNum(room.members.length)} / ${P.toBnNum(room.maxMembers)} জন`;
    document.getElementById('roomInviteCode').textContent = room.inviteCode;

    document.getElementById('membersListContainer').innerHTML = room.members.map(m => `
      <div class="member-item">
        <div style="display:flex;align-items:center;gap:10px;">
          <span class="avatar avatar-sm ${m.color}">${m.avatar}</span>
          <div>
            <div style="font-size:0.86rem;font-weight:700;">${m.name}${m.isMe ? ' (আপনি)' : ''}</div>
            <div class="muted" style="font-size:0.74rem;">${m.role}</div>
          </div>
        </div>
        <span class="online-dot" style="background:${m.online ? '#22c55e' : '#94a3b8'};" title="${m.online ? 'অনলাইন' : 'অফলাইন'}"></span>
      </div>
    `).join('');

    // Show add-member input only if room has space (< maxMembers, max 4)
    document.getElementById('addMemberBox').style.display = room.members.length < room.maxMembers && room.members.some(m=>m.isMe && m.role==='গ্রুপ লিডার') ? 'block' : 'none';

    // Right pane: Shared Media & Files
    const mediaMsgs = room.messages.filter(m => m.mediaType === 'image' || m.mediaType === 'video');
    const mediaGrid = document.getElementById('sharedMediaGrid');
    mediaGrid.innerHTML = mediaMsgs.length
      ? mediaMsgs.map(m => m.mediaType === 'image'
        ? `<div class="media-thumb" data-lightbox-src="${m.mediaUrl}" data-lightbox-name="${m.mediaName || 'ছবি'}"><img src="${m.mediaUrl}" alt="${m.mediaName || 'ছবি'}" /></div>`
        : `<div class="media-thumb" style="background:#0f172a;color:#fff;font-size:0.75rem;text-align:center;padding:6px;">🎬<br/>${(m.mediaName || 'ভিডিও').slice(0, 14)}</div>`
      ).join('')
      : '<p class="muted" style="grid-column:1/-1;font-size:0.8rem;">এখনো কোনো ছবি বা ভিডিও শেয়ার করা হয়নি।</p>';

    const fileMsgs = room.messages.filter(m => m.file);
    const filesEl = document.getElementById('sharedFilesList');
    filesEl.innerHTML = fileMsgs.length
      ? fileMsgs.map(m => `
        <div class="msg-file-card" style="margin-top:0;border:1px solid var(--border);">
          <span>📄</span>
          <div style="min-width:0;">
            <div style="font-size:0.8rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"><a href="${m.file.url}" download>${m.file.name}</a></div>
            <div class="muted" style="font-size:0.72rem;">${m.file.size} · ${m.senderName}</div>
          </div>
        </div>
      `).join('')
      : '<p class="muted" style="font-size:0.8rem;">কোনো PDF বা নোট ফাইল নেই।</p>';

    bindLightboxEvents(mediaGrid);
  }

  function renderMessages() {
    const room = getActiveRoom();
    const container = document.getElementById('chatMessagesContainer');
    if (!room) {container.innerHTML='<p class="muted">Create or join a group to start chatting.</p>';return;}
    const letters = ['ক', 'খ', 'গ', 'ঘ'];

    container.innerHTML = room.messages.map(msg => {
      const isOwn = msg.senderId === activeSenderId;
      const member = room.members.find(m => m.id === msg.senderId) || { avatar: msg.senderName.slice(0, 1), color: '' };

      let mediaHtml = '';
      if (msg.mediaType === 'image' && msg.mediaUrl) {
        mediaHtml = `<img src="${msg.mediaUrl}" alt="${msg.mediaName || 'ছবি'}" class="msg-media-img" data-lightbox-src="${msg.mediaUrl}" data-lightbox-name="${msg.mediaName || 'শেয়ার করা ছবি'}" />`;
      } else if (msg.mediaType === 'video' && msg.mediaUrl) {
        mediaHtml = msg.mediaExpiredNote
          ? `<div class="msg-file-card">🎬 <div><strong>${msg.mediaName || 'ভিডিও ক্লিপ'}</strong><div style="font-size:0.74rem;opacity:0.8;">নতুন সেশনে ভিডিও আবার আপলোড করুন</div></div></div>`
          : `<video class="msg-media-video" controls preload="metadata" src="${msg.mediaUrl}"></video>`;
      }

      let fileHtml = '';
      if (msg.file) {
        fileHtml = `
          <div class="msg-file-card">
            <span style="font-size:1.25rem;">📄</span>
            <div>
              <div style="font-size:0.85rem;font-weight:700;"><a href="${msg.file.url}" download>${msg.file.name}</a></div>
              <div style="font-size:0.74rem;opacity:0.8;">${msg.file.size} · স্টাডি ডকুমেন্ট</div>
            </div>
          </div>
        `;
      }

      let mcqHtml = '';
      if (msg.mcq) {
        const totalVotes = msg.mcq.votes.reduce((a, b) => a + b, 0);
        mcqHtml = `
          <div class="msg-mcq-card">
            <span class="pill pill-purple" style="font-size:0.7rem;">গ্রুপ MCQ পোল</span>
            <div style="font-weight:700;font-size:0.88rem;margin-top:6px;">${msg.mcq.question}</div>
            ${msg.mcq.options.map((opt, idx) => {
              const votes = msg.mcq.votes[idx] || 0;
              const isVoted = msg.mcq.userVoted === idx;
              const isRight = msg.mcq.userVoted !== undefined && idx === msg.mcq.correct;
              return `
                <button type="button" class="msg-mcq-opt ${isVoted ? 'voted' : ''}" data-vote-msg="${msg.id}" data-vote-opt="${idx}">
                  <span>${letters[idx]}) ${opt} ${isRight ? '✓' : ''}</span>
                  <span class="muted">${P.toBnNum(votes)} ভোট</span>
                </button>
              `;
            }).join('')}
            <div class="muted" style="font-size:0.72rem;margin-top:6px;">মোট ভোট: ${P.toBnNum(totalVotes)}</div>
          </div>
        `;
      }

      const reactionsHtml = msg.reactions
        ? Object.entries(msg.reactions).map(([em, cnt]) =>
            `<button type="button" class="react-chip" data-react-msg="${msg.id}" data-react-emoji="${em}">${em} ${P.toBnNum(cnt)}</button>`
          ).join('')
        : '';

      return `
        <div class="msg-row ${isOwn ? 'own' : ''}">
          <span class="avatar avatar-sm ${member.color}">${member.avatar}</span>
          <div>
            <div class="msg-bubble">
              <div class="msg-sender">${msg.senderName}</div>
              ${msg.replyTo ? `<div class="msg-reply-quote"><strong>${msg.replyTo.senderName}:</strong> ${msg.replyTo.text}</div>` : ''}
              ${msg.text ? `<div style="font-size:0.93rem;white-space:pre-wrap;">${msg.text}</div>` : ''}
              ${mediaHtml}
              ${fileHtml}
              ${mcqHtml}
              <div class="msg-time">
                <span>${msg.time}</span>
              </div>
            </div>
            <div class="msg-actions" style="${isOwn ? 'justify-content:flex-end;' : ''}">
              ${reactionsHtml}
              <button type="button" class="react-chip" data-react-msg="${msg.id}" data-react-emoji="👍" title="লাইক">+👍</button>
              <button type="button" class="react-chip" data-reply-msg="${msg.id}" title="রিপ্লাই দিন">↩ রিপ্লাই</button>
            </div>
          </div>
        </div>
      `;
    }).join('');

    container.scrollTop = container.scrollHeight;

    // Bind reactions
    container.querySelectorAll('[data-react-msg]').forEach(btn => {
      btn.addEventListener('click', () => {
        const m = room.messages.find(x => x.id === btn.dataset.reactMsg);
        if (!m) return;
        applyRoom(P.api("messages/"+m.id+"/react",{emoji:btn.dataset.reactEmoji}));
      });
    });

    // Bind reply
    container.querySelectorAll('[data-reply-msg]').forEach(btn => {
      btn.addEventListener('click', () => {
        const m = room.messages.find(x => x.id === btn.dataset.replyMsg);
        if (!m) return;
        replyingTo = { id:m.id,senderName: m.senderName, text: (m.text || m.mediaName || 'মিডিয়া').slice(0, 60) };
        document.getElementById('replyStagingText').textContent = `↩ ${replyingTo.senderName}-এর বার্তায় রিপ্লাই: "${replyingTo.text}"`;
        document.getElementById('replyStagingBar').style.display = 'flex';
        document.getElementById('chatMessageInput').focus();
      });
    });

    // Bind MCQ poll vote
    container.querySelectorAll('[data-vote-msg]').forEach(btn => {
      btn.addEventListener('click', () => {
        const m = room.messages.find(x => x.id === btn.dataset.voteMsg);
        if (!m || !m.mcq) return;
        const optIdx = Number(btn.dataset.voteOpt);
        if(m.mcq.userVoted===undefined) applyRoom(P.api("messages/"+m.id+"/vote",{option:optIdx}));
      });
    });

    bindLightboxEvents(container);
  }

  function bindLightboxEvents(scope) {
    scope.querySelectorAll('[data-lightbox-src]').forEach(el => {
      el.addEventListener('click', () => {
        document.getElementById('lightboxImg').src = el.dataset.lightboxSrc;
        document.getElementById('lightboxCaption').textContent = el.dataset.lightboxName || 'ছবি প্রিভিউ';
        document.getElementById('imageLightboxModal').classList.add('open');
      });
    });
  }

  function renderAll() {
    renderRoomsList();
    renderRoomHeaderAndInfo();
    renderMessages();
  }

  // Perspective Switcher
  document.getElementById('senderPerspectiveSelect').addEventListener('change', e => {
    activeSenderId = e.target.value;
    renderMessages();
  });

  // Search Rooms
  document.getElementById('roomSearchInput').addEventListener('input', e => {
    roomFilter = e.target.value;
    renderRoomsList();
  });

  // Right Pane Tabs (Members vs Shared Media)
  document.querySelectorAll('[data-info-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-info-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const isMembers = btn.dataset.infoTab === 'members';
      document.getElementById('roomMembersPane').style.display = isMembers ? 'block' : 'none';
      document.getElementById('roomMediaPane').style.display = isMembers ? 'none' : 'block';
    });
  });

  // Copy Invite Code
  document.getElementById('copyInviteBtn').addEventListener('click', () => {
    const code = document.getElementById('roomInviteCode').textContent;
    navigator.clipboard?.writeText(code).catch(() => {});
    P.showToast(`ইনভাইট কোড "${code}" কপি হয়েছে!`, 'success');
  });

  // Add 4th member when room has 3/4 members
  document.getElementById('addMemberConfirmBtn').addEventListener('click', () => {
    const room = getActiveRoom();
    const input = document.getElementById('newMemberNameInput');
    const email=input.value.trim();
    if(!room||!email)return;
    applyRoom(P.api("rooms/"+room.id+"/members",{email}));
    input.value="";
  });

  // Attachment Pickers (Image, Video, PDF/Document)
  const imageInput = document.getElementById('imageFileInput');
  const videoInput = document.getElementById('videoFileInput');
  const docInput = document.getElementById('docFileInput');

  document.getElementById('pickImageBtn').addEventListener('click', () => imageInput.click());
  document.getElementById('pickVideoBtn').addEventListener('click', () => videoInput.click());
  document.getElementById('pickDocBtn').addEventListener('click', () => docInput.click());

  function stageFile(file, forcedType) {
    if(!file)return;
    if(file.size>10*1024*1024){P.showToast("Maximum upload: 10 MB","error");return;}
    const type=forcedType || (file.type.startsWith("image/")?"image":file.type.startsWith("video/")?"video":"file");
    const name=file.name.replace(/[<>"&]/g,"_");
    stagedMedia={type,file,name,size:Math.ceil(file.size/1024)+" KB",url:type==="image"||type==="video"?URL.createObjectURL(file):""};
    showMediaStaging();
  }

  function showMediaStaging() {
    if (!stagedMedia) return;
    const bar = document.getElementById('mediaStagingBar');
    const prev = document.getElementById('mediaStagingPreview');
    if (stagedMedia.type === 'image') {
      prev.innerHTML = `<img src="${stagedMedia.url}" style="width:42px;height:42px;object-fit:cover;border-radius:8px;" /> <div><strong>🖼 ${stagedMedia.name}</strong><div class="muted" style="font-size:0.74rem;">${stagedMedia.size} · পাঠাতে প্রস্তুত</div></div>`;
    } else if (stagedMedia.type === 'video') {
      prev.innerHTML = `<span>🎬</span> <div><strong>${stagedMedia.name}</strong><div class="muted" style="font-size:0.74rem;">ভিডিও (${stagedMedia.size}) · পাঠাতে প্রস্তুত</div></div>`;
    } else {
      prev.innerHTML = `<span>📄</span> <div><strong>${stagedMedia.name}</strong><div class="muted" style="font-size:0.74rem;">ডকুমেন্ট (${stagedMedia.size}) · পাঠাতে প্রস্তুত</div></div>`;
    }
    bar.style.display = 'flex';
  }

  function clearStagedMedia() {
    if(stagedMedia?.url)URL.revokeObjectURL(stagedMedia.url);
    stagedMedia = null;
    document.getElementById('mediaStagingBar').style.display = 'none';
    imageInput.value = '';
    videoInput.value = '';
    docInput.value = '';
  }

  imageInput.addEventListener('change', e => stageFile(e.target.files[0], 'image'));
  videoInput.addEventListener('change', e => stageFile(e.target.files[0], 'video'));
  docInput.addEventListener('change', e => stageFile(e.target.files[0], 'file'));
  document.getElementById('cancelMediaBtn').addEventListener('click', clearStagedMedia);

  document.getElementById('cancelReplyBtn').addEventListener('click', () => {
    replyingTo = null;
    document.getElementById('replyStagingBar').style.display = 'none';
  });

  // Drag & Drop media onto chat window
  const dropZone = document.getElementById('chatDropZone');
  dropZone.addEventListener('dragover', e => {
    e.preventDefault();
    dropZone.style.borderColor = 'var(--primary)';
  });
  dropZone.addEventListener('dragleave', () => {
    dropZone.style.borderColor = '';
  });
  dropZone.addEventListener('drop', e => {
    e.preventDefault();
    dropZone.style.borderColor = '';
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      stageFile(e.dataTransfer.files[0]);
    }
  });

  // Send Message
  document.getElementById('chatComposerForm').addEventListener('submit', e => {
    e.preventDefault();
    const room = getActiveRoom();
    const input = document.getElementById('chatMessageInput');
    const text = input.value.trim();
    if (!text && !stagedMedia) return;

    if(!room){P.showToast("Create or join a group first.","error");return;}
    const form=new FormData();
    form.append("payload",JSON.stringify({text,reply:replyingTo?.id}));
    if(stagedMedia)form.append("file",stagedMedia.file);
    const result=P.api("rooms/"+room.id+"/messages",form);
    input.value="";replyingTo=null;
    document.getElementById("replyStagingBar").style.display="none";
    clearStagedMedia();applyRoom(result);
  });
  document.getElementById("simulateReplyBtn").style.display="none";
  document.getElementById("joinRoomBtn").onclick=()=>{
    const code=prompt("Enter group invite code");
    if(code)applyRoom(P.api("rooms/join",{code}));
  };

  // Create New 3-4 Person Group Modal
  const createModal = document.getElementById('createRoomModal');
  document.getElementById('openCreateRoomBtn').addEventListener('click', () => createModal.classList.add('open'));
  document.getElementById('createRoomForm').addEventListener('submit', e => {
    e.preventDefault();
    const name = document.getElementById('newRoomName').value.trim();
    const subject = document.getElementById('newRoomSubject').value;
    const maxMembers = Number(document.getElementById('newRoomCapacity').value);
    applyRoom(P.api("rooms/create",{name,subject,maxMembers}));
    createModal.classList.remove('open');
    document.getElementById('createRoomForm').reset();
    P.showToast(`"${name}" স্টাডি গ্রুপ তৈরি হয়েছে!`, 'success');
    renderAll();
  });

  // Share MCQ Poll Modal
  const mcqModal = document.getElementById('shareMcqModal');
  document.getElementById('openMcqShareBtn').addEventListener('click', () => mcqModal.classList.add('open'));
  document.getElementById('shareMcqForm').addEventListener('submit', e => {
    e.preventDefault();
    const room = getActiveRoom();
    if(!room)return;
    const q=document.getElementById("pollQ").value.trim();
    const opts=[0,1,2,3].map(i=>document.getElementById("pollOpt"+i).value.trim());
    const correct=Number(document.getElementById("pollCorrect").value);
    applyRoom(P.api("rooms/"+room.id+"/messages",{text:"নতুন MCQ",poll:{question:q,options:opts,correct}}));
    mcqModal.classList.remove('open');
    document.getElementById('shareMcqForm').reset();
    P.showToast('MCQ পোল গ্রুপে পোস্ট করা হয়েছে!', 'success');
    renderAll();
  });

  // Close Modals
  document.querySelectorAll('[data-close-modal]').forEach(btn => {
    btn.addEventListener('click', () => btn.closest('.modal-backdrop')?.classList.remove('open'));
  });

  renderAll();
  setInterval(async()=>{
    try{
      const res=await fetch("/api/rooms",{cache:"no-store"});
      if(!res.ok)return;
      const next=await res.json();
      if(JSON.stringify(next)!==JSON.stringify(P.state.rooms)){
        P.state.rooms=next;
        if(!next.some(r=>r.id===activeRoomId))activeRoomId=next[0]?.id;
        renderAll();
      }
    }catch{}
  },4000);
});
