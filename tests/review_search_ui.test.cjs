/* Synthetic DOM checks for the standalone review page; no browser or real labels. */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require(require.resolve('jsdom',{paths:[require('node:path').resolve('frontend')]}));
const html=fs.readFileSync('scripts/blind_044.html','utf8');
const turn=()=>new Promise(resolve=>setImmediate(resolve));
const song={song_id:'canonical',title:"There's Nothing Holdin' Me Back",artist:'Shawn Mendes',match_kind:'spelling'};

function setup(){
  const dom=new JSDOM(html,{url:'http://localhost:8769/',runScripts:'outside-only'});
  const w=dom.window,requests=[];
  w.matchMedia=()=>({matches:false});
  w.fetch=path=>{
    if(!path.startsWith('/api/catalog-search'))return new Promise(()=>{});
    return new Promise((resolve,reject)=>requests.push({path,resolve,reject}));
  };
  w.eval(html.match(/<script>([\s\S]*?)<\/script>/)[1]+'\nwindow.reviewHarness={move,getState:()=>state,getPacket:()=>packet,seed:(p,s)=>{mountPlayer=()=>{};packet=p;state=s;current=0;render()}};');
  w.reviewHarness.seed({packet_sha256:'0'.repeat(64),payload:{synthetic:true,videos:[{video_id:'synthetic01',title:'Synthetic'}],chapters:[0,1].map(chapter_index=>({video_id:'synthetic01',chapter_index,start:20*chapter_index,end:20*(chapter_index+1)})),catalog:[song]}},{reviewed:0,total:2,reviews:{}});
  const $=id=>w.document.getElementById(id);
  const choose=target=>{w.document.querySelector('input[value=singing]').checked=true;$('target').value=target;$('target').dispatchEvent(new w.Event('change'))};
  const input=(id,value)=>{$(id).value=value;$(id).dispatchEvent(new w.Event('input'))};
  const respond=(request,matches,total=matches.length)=>request.resolve({ok:true,json:async()=>({query:new URL(request.path,w.location).searchParams.get('q'),total,metadata_only:true,matches})});
  return {dom,w,$,requests,choose,input,respond};
}

test('catalog search shows states without automatic selection and rejects stale responses',async()=>{
  const h=setup();
  try{
    h.choose('catalog_song');
    assert.match(h.$('search-status').textContent,/찾고 있어요/);
    h.respond(h.requests.at(-1),[song]);await turn();
    assert.equal(h.$('song-id').value,'');
    assert.match(h.$('song-id').textContent,/철자 유사/);
    h.input('search','old');const old=h.requests.at(-1);
    h.input('search','new');const current=h.requests.at(-1);
    const safe={...song,song_id:'safe',title:'<img src=x onerror=alert(1)>',match_kind:'text'};
    h.respond(current,[safe]);await turn();h.respond(old,[song]);await turn();
    assert.match(h.$('song-id').textContent,/<img src=x/);
    assert.equal(h.$('song-id').querySelector('img'),null);
    assert.equal(h.$('song-id').value,'');
    h.input('search','none');h.respond(h.requests.at(-1),[]);await turn();
    assert.match(h.$('search-status').textContent,/찾지 못했어요/);
    h.input('search','fail');h.requests.at(-1).reject(new Error('synthetic offline'));await turn();
    assert.match(h.$('search-status').textContent,/검색 연결에 실패/);
    h.input('search','pending');const pending=h.requests.at(-1);
    h.w.reviewHarness.move(1);h.respond(pending,[song]);await turn();
    assert.equal(h.$('song-id').value,'');
    assert.equal(h.$('song-id').options.length,0);
    h.choose('catalog_song');const modeRequest=h.requests.at(-1);
    h.choose('unresolved');h.respond(modeRequest,[song]);await turn();
    assert.equal(h.$('song-id').options.length,1);
    h.w.reviewHarness.getState().reviews['synthetic01:0']={kind:'singing',target:'catalog_song',song_id:'canonical',title:'',artist:''};h.w.reviewHarness.move(0);
    assert.equal(h.$('song-id').value,'canonical');
    h.respond(h.requests.at(-1),[]);await turn();
    assert.equal(h.$('song-id').value,'canonical');
  }finally{h.dom.window.close()}
});

test('typed outside metadata stays unchanged until an explicit canonical candidate click',async()=>{
  const h=setup();
  try{
    h.choose('out_of_catalog');
    h.input('song-title',"There's Noting Holdin' Me Back");const old=h.requests.at(-1);
    h.input('song-artist','Shawn Mendes');const current=h.requests.at(-1);
    assert.match(current.path,/Shawn/);
    assert.equal(h.$('target').value,'out_of_catalog');
    h.respond(current,[song]);await turn();h.respond(old,[]);await turn();
    assert.equal(h.$('target').value,'out_of_catalog');
    assert.equal(h.$('song-title').value,"There's Noting Holdin' Me Back");
    assert.equal(h.$('song-id').value,'');
    assert.match(h.$('outside-matches').textContent,/철자 유사/);
    assert.equal(h.$('outside-matches').querySelectorAll('button').length,1);
    h.$('outside-matches').querySelector('button').click();
    assert.equal(h.$('target').value,'catalog_song');
    assert.equal(h.$('song-id').value,'canonical');
    h.respond(h.requests.at(-1),[]);await turn();
    assert.equal(h.$('song-id').value,'canonical');
    assert.equal(Object.keys(h.w.reviewHarness.getState().reviews).length,0);
    h.choose('out_of_catalog');const stale=h.requests.at(-1);
    h.input('song-title','x'.repeat(201));await turn();
    assert.match(h.$('outside-status').textContent,/200자/);
    h.respond(stale,[song]);await turn();
    assert.equal(h.$('outside-matches').textContent,'');
    h.input('song-title','');h.input('song-artist','');
    assert.match(h.$('outside-status').textContent,/제목이나 가수/);
    h.input('song-title','empty');h.respond(h.requests.at(-1),[]);await turn();
    assert.match(h.$('outside-status').textContent,/찾지 못했어요/);
    h.input('song-title','offline');h.requests.at(-1).reject(new Error('synthetic offline'));await turn();
    assert.match(h.$('outside-status').textContent,/검색 연결에 실패/);
    assert.ok(h.requests.every(request=>request.path.startsWith('/api/catalog-search?q=')));
  }finally{h.dom.window.close()}
});

test('restored choice respects sixty results and user clearing it during loading',async()=>{
  const h=setup();
  try{
    h.w.reviewHarness.getState().reviews['synthetic01:0']={kind:'singing',target:'catalog_song',song_id:'canonical',title:'',artist:''};
    h.w.reviewHarness.move(0);
    const many=Array.from({length:60},(_,i)=>({...song,song_id:'other'+i}));
    h.respond(h.requests.at(-1),many,100);await turn();
    assert.equal(h.$('song-id').value,'canonical');
    assert.equal(h.$('song-id').options.length,61);
    h.w.reviewHarness.move(0);
    h.$('song-id').value='';h.$('song-id').dispatchEvent(new h.w.Event('change'));
    h.respond(h.requests.at(-1),many,100);await turn();
    assert.equal(h.$('song-id').value,'');
  }finally{h.dom.window.close()}
});

test('all-calibration purpose is distinct from independent evaluation',()=>{
  const h=setup();
  try{
    const packet=h.w.reviewHarness.getPacket();
    packet.payload.videos[0].assigned_split='calibration';h.w.reviewHarness.move(0);
    assert.equal(h.$('purpose').hidden,false);
    assert.match(h.$('purpose').textContent,/보정 전용/);
    assert.match(h.$('purpose').textContent,/서비스 정확도를 판정하는 테스트가 아니에요/);
    packet.payload.videos.push({video_id:'other',assigned_split:'test'});h.w.reviewHarness.move(0);
    assert.equal(h.$('purpose').hidden,true);
    assert.equal(Object.keys(h.w.reviewHarness.getState().reviews).length,0);
  }finally{h.dom.window.close()}
});
