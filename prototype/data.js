// Fictional sample data. Covers correspond to the index in this list.
const samples = [
  ['Alpine Lake Survey','CSV',19540,'Water,Climate',1,'Lake temperature and dissolved oxygen by sampling site.','Lake','Surface °C','Oxygen mg/L','Aster,Pine,North,Flint',11,6],
  ['Desert Climate Data','JSON',8200,'Climate,Weather',1,'Daily temperature and rainfall at desert weather stations.','Station','High °C','Rain mm','Ridge,Dry wash,Mesa,Dunes',31,0],
  ['Forest Biodiversity','CSV',31300,'Ecology,Forestry',2,'Tree species, heights and canopy sizes across forest plots.','Species','Height m','Crown m','Cedar,Fir,Pine,Spruce',14,2],
  ['Ocean Surface Currents','JSON',14980,'Marine,Oceanography',3,'Current speeds and directions from coastal buoys.','Buoy','Speed cm/s','Bearing °','Buoy 07,Buoy 13,Buoy 23,Buoy 41',18,267],
  ['Urban Mobility Trends','TSV',23250,'Transport,Urban',4,'Trip times and distances for city transit routes.','Route','Time min','Trip km','Harbor,Central,Circle,West',24,6],
  ['Crop Yield Analysis','CSV',19860,'Agriculture,Land use',2,'Field sizes and harvests at sample farms.','Crop','Area ha','Yield t/ha','Corn,Wheat,Rice,Barley',27,3],
  ['Glacier Retreat','CSV',7400,'Climate,Ice',1,'Change in glacier length at reference stations.','Region','Retreat m','Ice °C','North,East,South,West',17,-15],
  ['Wetland Bird Counts','JSON',3220,'Wildlife,Ecology',2,'Waterbirds observed at protected wetlands.','Species','Count','Area ha','Heron,Egret,Ibis,Crane',11,8],
  ['Shoreline Monitoring','CSV',17800,'Water,Coast',3,'Tidal ranges and wave heights at coastal stations.','Station','Tide m','Wave m','Reef,Cape,Headland,Pier',0,1],
  ['Night Sky Brightness','TSV',22900,'Light,Observations',4,'Light levels at permanent observation stations.','Site','Lux','Cloud %','Summit,Ridge,Base,Valley',0,33],
  ['River Basin Study','CSV',11224,'Hydrology,Water',3,'Water flow and turbidity across a river basin.','Reach','Flow m³/s','Turbidity','Upper,North,South,Lower',15,11],
  ['Island Habitat Map','JSON',3100,'Ecology,Marine',2,'Reef coverage and island habitats.','Zone','Coral %','Grass %','Lagoon,East,West,Reef',52,21]
];
const day=86400000, capacity=50*1024*1024;
function sampleBlob(i){
  const row=samples[i], [,type,n]=row, names=row[9].split(',');
  const keys=['Site ID','Date',...row.slice(6,9)], sep=type==='TSV'?'\t':',';
  const json=type==='JSON', lines=json?[]:[keys.join(sep)];
  for(let j=0;j<n;j++){
    const a=row[10]+(j*7+3)%47/10, b=row[11]+(j*5+2)%21/10;
    const values=['ST-'+String(j+101).padStart(4,'0'),new Date(Date.UTC(2025,0,1)+(j%365)*day).toISOString().slice(0,10),names[j%4],row[7]==='Count'?Math.round(a):+a.toFixed(1),+b.toFixed(1)];
    lines.push(json?JSON.stringify(Object.fromEntries(keys.map((k,m)=>[k,values[m]]))):values.join(sep));
  }
  return new Blob([json?'[\n'+lines.join(',\n')+'\n]':lines.join('\n')+'\n'],{type:json?'application/json':'text/plain'});
}
function seed(){
  const now=Date.now(), times=[.1,.35,1,2,3,5,8,10,12,14,16,20];
  const items=samples.map(([name,type,count,tags,group,desc],i)=>{
    const meta={name,tags:tags.split(','),col:'c'+group,desc};
    const file=name.toLowerCase().replaceAll(' ','-')+'.'+type.toLowerCase();
    const date=now-times[i]*day, blob=sampleBlob(i);
    return {...meta,id:'d'+i,art:i,type,file,blob,date,star:[0,2,5].includes(i),versions:[{...meta,note:'Uploaded '+file,at:date}]};
  });
  return {items,folders:['Climate research','Biodiversity','Marine studies','Urban planning'].map((name,i)=>({name,id:'c'+(i+1)})),
    profile:{name:'Sample User',email:'',role:'Owner',start:'library',view:'grid',format:'medium',reduce:false},
    activity:items.map(d=>({what:'Uploaded',name:d.name,at:d.date,id:d.id})),recent:[]};
}
function connect(){
  return new Promise((resolve,reject)=>{
    const r=indexedDB.open('datalib-design-v1',1);
    r.onupgradeneeded=()=>r.result.createObjectStore('library');
    r.onsuccess=()=>resolve(r.result);
    r.onerror=r.onblocked=()=>reject(Error('Storage unavailable'));
  });
}
function transact(database,value){
  return new Promise((resolve,reject)=>{
    const tx=database.transaction('library',value?'readwrite':'readonly'), os=tx.objectStore('library');
    const r=value?os.put(value,'workspace'):os.get('workspace');
    tx.oncomplete=()=>resolve(r.result);
    tx.onerror=tx.onabort=()=>reject(Error('Storage unavailable'));
  });
}
