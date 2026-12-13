const fs=require("node:fs"),vm=require("node:vm"),a=require("node:assert/strict"),path=require("node:path");
const code=fs.readFileSync(path.join(__dirname,"../apps-script/Central_SketchUp_Learning_Orchestrator_20260903.gs"),"utf8");
const manifest={qa:{content_extracted:true},model:{}};
const bundle={seeds:[{seed_id:"FIXTURE_SEED",seed_type:"SPACE"}]};
for(const final of [false,true])for(const provider of [false,true])for(const local of [false,true]){
 const logs=[],central=[];
 const sheets={SKP_MODEL_MANIFEST:{},SKP_SEED_LIBRARY:{},SKP_RUNTIME_LOG:{appendRow:r=>logs.push(r)},"35_INTERNAL_SEED_REGISTRY":{appendRow:r=>central.push(r)}};
 const c=vm.createContext({SpreadsheetApp:{openById:()=>({}),flush:()=>{}},console});
 vm.runInContext(code,c);
 c.requireSkpSheet_=(_,n)=>sheets[n]; c.skpFindInColumn_=s=>s!==sheets.SKP_RUNTIME_LOG; c.skpNow_=()=>"TEST";
 const result=c.ingestCentralSketchupLearningResult({fileId:"fixture",modelId:"fixture",runId:"TEST",manifest,seedBundle:bundle,receipt:{ok:true,final_qa_pass:final,drive_readback_x2:provider,local_mount_readback:local},finalQaPass:final,driveReadbackX2:provider||local});
 a.equal(result.ok,true);a.equal(result.finalQaPass,false);a.equal(result.driveReadbackX2,false);
 a.equal(result.centralSeedPromoted,0);a.equal(result.status,"SKP_CONTENT_QA_PENDING");a.equal(central.length,0);
 a.equal(logs[0][10],"STAGE_ONLY_NO_FINAL_ACK");
}
console.log("8/8 legacy flag combinations held");
