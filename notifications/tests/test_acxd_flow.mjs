import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";
import {emailSmsPatch} from "../acxd/email_sms_patch.mjs";
const flow={nodes:{},slotTypes:[]};
const add=(name,type="basic",slot)=>{const nodeId=randomUUID(),n={nodeId,type,messages:[],metadata:{name,stateModifications:[]},childNodes:[]};if(slot)n.metadata.choice={slotTypeId:slot};flow.nodes[nodeId]=n;return n;};
const start=add("resetPhoneForNewText"),capture=add("capturePhone","user_choice","customerPhone"),confirm=add("confirmPhone","user_choice","smsConfirmed");
const exit=add("exitSms"),decline=add("exitDecline"),recover=add("gracefulRecovery"),done=add("continueCall");
start.metadata.stateModifications=[{type:"slot",name:"customerPhone",modification:"clear"}];start.childNodes=[{nodeId:capture.nodeId,conditions:[]}];
capture.childNodes=[{nodeId:confirm.nodeId,conditions:[{operator:"exists"}]},{nodeId:recover.nodeId,conditions:[{operator:"not_exists"}]}];
confirm.childNodes=[{nodeId:exit.nodeId,conditions:[{operator:"eq",right:{value:"YES"}}]},{nodeId:start.nodeId,conditions:[{operator:"eq",right:{value:"NO"}}]}];
exit.metadata.stateModifications=[{type:"context",name:"notificationChannel",modification:"set",value:{type:"constant",value:"sms"}},{type:"context",name:"notificationConsent",modification:"set",value:{type:"constant",value:true}}];exit.childNodes=[{nodeId:done.nodeId,conditions:[]}];
for(const name of ["routeOpeningReply","routeOpeningRetryReply","routeOpeningFinalReply"]){const n=add(name,"choice");n.childNodes=[
 {nodeId:start.nodeId,conditions:[{left:{name:"deliveryReply"},operator:"matches_regex",right:{value:"^(text|1)$"}}]},
 {nodeId:done.nodeId,conditions:[{left:{name:"deliveryReply"},operator:"matches_regex",right:{value:"^(email|2)$"}}]},
 {nodeId:decline.nodeId,conditions:[]}];}
const original=structuredClone(flow),p=emailSmsPatch(flow);
assert.deepEqual(flow,original);
assert.deepEqual(emailSmsPatch({...flow,nodes:p.nodes}).nodes,p.nodes,"Reapplying clones must be stable.");
assert.equal(p.nodes[p.cloneExit].metadata.stateModifications.find(m=>m.name==="notificationChannel").value.value,"email_request");
for(const id of p.sourceIds)assert.deepEqual(p.nodes[id],flow.nodes[id],"Original SMS capture changed.");
for(const name of ["routeOpeningReply","routeOpeningRetryReply","routeOpeningFinalReply"]){const n=Object.values(p.nodes).find(n=>n.metadata?.name===name);assert.equal(n.childNodes[0].nodeId,start.nodeId);assert.equal(n.childNodes[1].nodeId,p.cloneStart);assert.equal(n.childNodes[2].nodeId,decline.nodeId);}
const clonedCapture=Object.values(p.nodes).find(n=>n.metadata?.name==="emailBySms_capturePhone");assert.ok(clonedCapture.messages[0].body.includes("email by text"));
const clonedConfirm=Object.values(p.nodes).find(n=>n.metadata?.name==="emailBySms_confirmPhone");assert.ok(clonedConfirm.messages[0].body.includes("reply with your email"));assert.equal(clonedConfirm.type,"user_choice");assert.ok(clonedConfirm.childNodes.every(e=>e.conditions.length>0));
assert.equal(clonedConfirm.childNodes[1].nodeId,p.cloneStart,"No must recapture the number in the cloned path.");
console.log("LOCAL FLOW CHECKS PASSED: Email selects consented SMS collection; original SMS and skip preserved; correction, listening branches and reruns verified.");
