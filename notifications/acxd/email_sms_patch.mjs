import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";

export function emailSmsPatch(flow){
  const nodes=structuredClone(flow.nodes);
  const named=name=>{const found=Object.values(nodes).filter(n=>n.metadata?.name===name);assert.equal(found.length,1,"Expected node: "+name);return found[0];};
  const start=named("resetPhoneForNewText"),decline=named("exitDecline"),recovery=named("gracefulRecovery");
  const exits=Object.values(nodes).filter(n=>!n.metadata?.name?.startsWith("emailBySms_")&&n.metadata?.stateModifications?.some(m=>m.name==="notificationConsent"&&m.value?.value===true)&&n.metadata?.stateModifications?.some(m=>m.name==="notificationChannel"&&m.value?.type==="constant"&&m.value.value==="sms"));
  assert.equal(exits.length,1,"Expected original SMS export.");const smsExit=exits[0];
  const boundary=new Set([smsExit.nodeId,decline.nodeId,recovery.nodeId]);
  const selected=new Set(),visit=id=>{if(selected.has(id)||[decline.nodeId,recovery.nodeId].includes(id))return;
    assert.ok(nodes[id],"Phone target missing: "+id);selected.add(id);if(boundary.has(id))return;
    for(const e of nodes[id].childNodes??[])visit(e.nodeId);
  };visit(start.nodeId);assert.ok(selected.has(smsExit.nodeId),"Phone path never reaches consent.");
  for(const id of selected)assert.ok(!/captureEmail|welcome|routeOpening|emailBySms_/i.test(nodes[id].metadata?.name??""),"Unexpected phone-subtree node: "+id);
  const mapping=new Map();for(const id of selected){const name="emailBySms_"+nodes[id].metadata.name;
    const old=Object.values(nodes).filter(n=>n.metadata?.name===name);assert.ok(old.length<=1,"Duplicate cloned node.");mapping.set(id,old[0]?.nodeId??randomUUID());
  }
  for(const id of selected){const source=flow.nodes[id],clone=structuredClone(source);clone.nodeId=mapping.get(id);
    clone.metadata={...clone.metadata,name:"emailBySms_"+source.metadata.name};
    for(const edge of clone.childNodes??[])if(mapping.has(edge.nodeId))edge.nodeId=mapping.get(edge.nodeId);
    let body,type="text";
    if(clone.type==="user_choice"&&clone.metadata.choice?.slotTypeId==="customerPhone")
      body="To collect your email by text, what mobile number should we use? Say the ten digits, or enter ten digits followed by pound.";
    if(clone.type==="user_choice"&&clone.metadata.choice?.slotTypeId==="smsConfirmed"){
      type="ssml";body='<speak>I heard <say-as interpret-as="digits">{customerPhone:NLX.Slot}</say-as>. May we text this number so you can reply with your email address? Say yes, or say no to enter a different number.</speak>';
    }
    if(body){const previous=nodes[clone.nodeId]?.messages;
      clone.messages=previous?.length===1&&previous[0].type===type&&previous[0].body===body?previous:[{type,body,messageId:randomUUID()}];
    }
    if(id===smsExit.nodeId){
      const channel=clone.metadata.stateModifications.find(m=>m.name==="notificationChannel");channel.value={type:"constant",value:"email_request"};
      assert.ok(clone.metadata.stateModifications.some(m=>m.name==="notificationConsent"&&m.value?.value===true));
    }
    nodes[clone.nodeId]=clone;
  }
  for(const name of ["routeOpeningReply","routeOpeningRetryReply","routeOpeningFinalReply"]){
    const route=named(name),matches=route.childNodes.filter(e=>e.conditions?.some(c=>c.left?.name==="deliveryReply"&&c.operator==="matches_regex"&&new RegExp(c.right.value).test("email")&&!new RegExp(c.right.value).test("text")));
    assert.equal(matches.length,1,"Expected one email menu path: "+name);matches[0].nodeId=mapping.get(start.nodeId);
  }
  for(const id of selected)assert.deepEqual(nodes[id],flow.nodes[id],"Original SMS node changed: "+id);
  for(const n of Object.values(nodes))for(const e of n.childNodes??[])assert.ok(nodes[e.nodeId],"Missing target: "+e.nodeId);
  return {nodes,cloneStart:mapping.get(start.nodeId),cloneExit:mapping.get(smsExit.nodeId),sourceIds:[...selected]};
}
