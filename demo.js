const roster=[
 ['Nexus','#ffffff','Dirección técnica','Rick plantea el reto: una distribuidora pierde pedidos entre llamadas y planillas. Nexus define el recorrido de cada pedido y reparte las tareas.'],
 ['Pulse','#ffce24','Marketing, ventas e inteligencia comercial','¿En qué paso se pierden las ventas? Pulse entrevista al equipo comercial y diseña un tablero para detectar pedidos sin seguimiento.'],
 ['Pixel','#ff53ba','Aplicaciones móviles y de escritorio','Pixel diseña la pantalla donde un vendedor registra un pedido desde el teléfono y comprueba si quedó guardado.'],
 ['Flux','#5de03a','Desarrollo Laravel','Flux construye el panel web en Laravel para asignar responsables y seguir cada pedido desde la recepción hasta el despacho.'],
 ['Vector','#368cff','APIs e integraciones','Vector conecta el panel con el inventario y evita que un reintento del teléfono duplique un pedido.'],
 ['Atlas','#995529','Infraestructura y observabilidad','Atlas configura el entorno y las alertas para que el equipo se entere si la sincronización de inventario deja de funcionar.'],
 ['Cipher','#ff3128','CI/CD y seguridad','Cipher incorpora pruebas de permisos al despliegue: un vendedor no debe ver pedidos ajenos.'],
 ['Echo','#a06aff','Documentación técnica','Echo prepara la guía de operación. Nexus revisa la entrega y Rick decide si está lista para el cliente. ¿Qué proceso de tu negocio quieres mejorar?']
]
const $=id=>document.getElementById(id)
let scene,index=-1
const buttons=roster.map(([name,color],i)=>{
 const b=document.createElement('button');const img=new Image();img.src=`assets/${name}.png`;img.alt='';b.append(img,name);b.onclick=()=>select(i);b.style.color=color;document.querySelector('nav').append(b);return b
})
function select(i){
 index=i;const entry=roster[i];buttons.forEach((b,j)=>b.setAttribute('aria-pressed',i===j))
 $('count').textContent=entry?`CASO DEMO · 0${i+1} / 08`:'RECORRIDO GUIADO'
 $('title').textContent=entry?entry[0]+' · '+entry[2]:'Del pedido perdido al despacho'
 $('copy').textContent=entry?entry[3]:'Una distribuidora recibe pedidos por teléfono y pierde ventas entre planillas. Explora cómo abordaría el equipo este caso ficticio, paso a paso.'
 $('next').textContent=i===7?'Volver a la oficina ↺':`Ver a ${roster[i+1][0]} →`
 if(scene){scene.update(team(i));if(i<0)scene.reset()}
}
function team(i){return roster.map(([name,color,role],j)=>({id:name,name,color,role,status:i===j?'running':'idle'}))}
$('next').onclick=()=>select(index===7?-1:index+1);$('home').onclick=()=>select(-1);select(-1)
try{const {mount}=await import('./scene.js');scene=mount($('map'),team(index),id=>select(roster.findIndex(a=>a[0]===id)));$('map').dataset.ready='true'}catch{ $('map').parentElement.style.display='none';document.querySelector('aside').prepend(Object.assign(document.createElement('p'),{textContent:'Vista 3D no disponible. Puedes recorrer el caso con los botones del equipo.'}));document.querySelector('main').style.display='block'}
