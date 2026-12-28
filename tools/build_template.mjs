import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
const base=path.dirname(fileURLToPath(import.meta.url));
// Optional regeneration. Only the synthetic data exported by tools/template_data.py.
const {products,books,pack}=JSON.parse(await fs.readFile(process.argv[2],'utf8'));
const last=products.length+1, max=86;
const val=(sh,a,v)=>{if(v!==''&&v!=null)sh.getRange(a).values=[[typeof v=='string'&&v.startsWith('=')?"'"+v:v]]};
const fx=(sh,a,v)=>sh.getRange(a).formulas=[['='+v]];
const fmt=(sh,a)=>sh.getRange(a).format;
const font={name:'Arial',size:10,color:'#000000'};
const rub='#,##0.00',integer='#,##0',day='dd.mm.yyyy',mid={style:'medium',color:'#444444'},line={style:'thin',color:'#6B6B6B'};
const box=(sh,a)=>{fmt(sh,a).borders={insideHorizontal:line,insideVertical:line,left:mid,right:mid,top:mid,bottom:mid}};
const head=(sh,a)=>{let f=fmt(sh,a);f.font={...font,bold:true};f.fill='#EFEFEF';f.horizontalAlignment='center';f.borders={top:mid,bottom:mid,left:mid,right:mid,insideVertical:line}};
function span(sh,a,v){sh.getRange(a).merge();val(sh,a.split(':')[0],v)}
function setup(sh,range,widths,title){
 sh.showGridLines=false;
 const f=fmt(sh,range);f.font=font;f.rowHeight=23;f.wrapText=true;f.verticalAlignment='center';f.horizontalAlignment='left';
 widths.forEach((x,i)=>sh.getCell(0,i).format.columnWidth=x);
 sh.printLayout={orientation:widths.length>4?'landscape':'portrait',fitToPage:true,fitToWidth:1,fitToHeight:0,margins:{left:0.3,right:0.3,top:0.4,bottom:0.4,header:0.1,footer:0.1}};
 if(!title)return;
 let end=String.fromCharCode(64+widths.length);
 fmt(sh,'A1').rowHeight=6;fmt(sh,'A4').rowHeight=6;
 span(sh,'B2:'+end+'2',title);fmt(sh,'B2:'+end+'2').font={...font,bold:true,size:15};fmt(sh,'B2:'+end+'2').borders={bottom:line};fmt(sh,'B2').rowHeight=31;
 val(sh,'B3',sh.name);fmt(sh,'B3').font.bold=true;
}
const putrow=(sh,row,arr,start=1)=>sh.getRangeByIndexes(row-1,start,1,arr.length).values=[arr];
function warn(sh,range,rule){sh.getRange(range).conditionalFormats.addCustom(rule,{font:{bold:true},fill:'#E5E5E5'})}
const drop=(sh,a,values)=>sh.getRange(a).dataValidation={rule:{type:'list',values}};
const num=(sh,a,format)=>sh.getRange(a).setNumberFormat(format);
function catalog(sh){
 setup(sh,'A1:J'+last,[29,23,45,27,18,12,17,41,39,15]);
 let fields=['Код для заказа','Артикул','Наименование','Размеры и группа','Цена с НДС, руб.','Ед.','Проверка','Примечание','Прайс и лист','Ячейка цены'];
 putrow(sh,1,fields,0);
 const data=products.map(p=>[p.key,p.sku||null,p.name,p.info||null,p.price/100,p.unit,p.blocked?'Уточнить':'Доступно',p.note||null,p.kind+'\n'+p.sheet.trim(),p.ref]);
 sh.getRange('A2:J'+last).values=data;
 const tb=sh.tables.add('A1:J'+last,true,'Items');tb.style='TableStyleLight1';tb.showFilterButton=true;tb.showBandedRows=false;
 num(sh,'A2:B'+last,'@');num(sh,'E2:E'+last,rub);
 fmt(sh,'E2:E'+last).horizontalAlignment='right';fmt(sh,'F2:G'+last).horizontalAlignment='center';fmt(sh,'J2:J'+last).horizontalAlignment='center';
 fmt(sh,'A2:J'+last).rowHeight=37;
 for(let i=0;i<data.length;i++)if(data[i][7]?.length>58||data[i][2].length>65||data[i][3]?.length>41)sh.getCell(i+1,0).format.rowHeight=65;
 box(sh,'A1:J'+last);head(sh,'A1:J1');fmt(sh,'A1').rowHeight=36;sh.freezePanes.freezeRows(1);
 warn(sh,'G2:G'+last,'=G2="Уточнить"');
}
function positions(sh,d){
 setup(sh,'A1:J86',[2,29,12,24,41,26,10,17,19,12],'Расчёт стоимости мебели');
 span(sh,'C3:J3','Вставьте коды и количества в столбцы B и C как значения. Для выбора по названию откройте «Каталог».');
 span(sh,'B5:D5','Стоимость мебели с НДС 22%, руб.');fx(sh,'E5','IF(COUNTA(B7:C86)=0,"",IF(COUNTIF(D7:D86,"Готово")=COUNT(I7:I86),IF(COUNTA(B7:C86)=COUNT(I7:I86)*2,SUM(I7:I86),"Проверьте позиции"),"Проверьте позиции"))');
 num(sh,'E5',rub);fmt(sh,'E5').horizontalAlignment='right';fmt(sh,'B5:E5').font.bold=true;
 span(sh,'F5:J5','Цены из подключённого каталога.');
 putrow(sh,6,['Код из каталога','Кол-во','Проверка','Наименование','Размеры и группа','Ед.','Цена, руб.','Сумма, руб.','№ в базе']);
 if(d.lines?.length)sh.getRange('B7:C'+(6+d.lines.length)).values=d.lines.map(x=>Array.isArray(x)?x:[x.key,x.qty]);
 const ref=(c)=>`'Каталог'!$${c}$2:$${c}$5001`;
 let all=[];
 for(let i=7;i<=max;i++){
   let k='B'+i,q='C'+i,j='J'+i,st='D'+i;
   let ix=c=>`INDEX(${ref(c)},${j})`;
   let inp=c=>`=IF(${j}="","",${ix(c)})`;
   let check=`=IF(${k}="",IF(${q}="","","Укажите код"),IF(${j}="",IF(COUNTIF(${ref('B')},${k})>1,"Выберите вариант","Код не найден"),IF(${ix('G')}="Уточнить","См. примечание",IF(COUNTIF($B$7:$B$86,${k})>1,"Повтор кода",IF(COUNT(${q})=0,"Укажите кол-во",IF(OR(${q}<=0,INT(${q})<>${q}),"Нужно целое > 0","Готово"))))))`;
   let match=`=IF(${k}="","",IF(OR(SUBSTITUTE(${k},"*","")<>${k},SUBSTITUTE(${k},"?","")<>${k},COUNTIF(${ref('A')},${k})<>1),"",MATCH(${k},${ref('A')},0)))`;
   all.push([check,inp('C'),`=IF(${j}="","",IF(${ix('D')}=0,"",${ix('D')}))`,inp('F'),`=IF(${st}="Готово",${ix('E')},"")`,`=IF(${st}="Готово",ROUND(H${i}*C${i},2),"")`,match]);
 }
 sh.getRange('D7:J86').formulas=all;
 num(sh,'B7:B86','@');num(sh,'C7:C86',integer);num(sh,'H7:I86',rub);
 for(const a of ['C7:C86','H7:J86'])fmt(sh,a).horizontalAlignment='right';
 fmt(sh,'G7:G86').horizontalAlignment='center';
 sh.dataValidations.add({range:'C7:C86',rule:{type:'whole',operator:'greaterThan',formula1:0}});
 fmt(sh,'B7:J86').rowHeight=51;fmt(sh,'A6').rowHeight=33;box(sh,'B6:J86');head(sh,'B6:J6');sh.freezePanes.freezeRows(6);warn(sh,'D7:D86','=AND(D7<>"",D7<>"Готово")');
}
function shipping(sh,d){
 setup(sh,'A1:I38',[2,27,24,15,15,15,15,17,16],'Доставка по России');
 span(sh,'C3:I3','Укажите города и упаковку. Программа запросит тариф перевозчика на всю партию перед выпуском PDF.');
 const r=d.freight||{},auto=['ПЭК','КИТ','СДЭК'].includes(d.transport);
 const rows=[
 ['Расчёт',d.transport||'Самовывоз','ПЭК работает без ключа. КИТ и СДЭК подключаются через «Ключи перевозчиков».'],
 ['Откуда',d.origin,'Город отправления. Для самовывоза города и места не нужны.'],
 ['Куда',d.destination,'Город получения. ТК получает маршрут и параметры груза. КИТ также получает стоимость мебели.'],
 ['Схема',d.scheme||'Терминал — терминал','Забор и развоз включаются только при выборе адресной услуги.'],
 ['Упаковка',d.pack||'Вручную','Для партии из одинаковых комплектов выберите NOMAD. Для других грузов заполните строки 17–26.'],
 ['Перевозчик',r.carrier||d.carrier,'Для ручного тарифа укажите ТК, стоимость всего рейса, срок и дату расчёта.'],
 ['Тариф за партию, руб.',r.amount?r.amount/100:d.charge,'Сумму из сервиса программа запишет при выпуске. При изменении параметров запросите новый расчёт.'],
 ['Срок в пути, суток',r.days||d.transit,'Указывайте количество суток или диапазон. Срок перевозки не включает изготовление.'],
 ['Дата тарифа',r.rated||d.rated,'Ручной тариф проверяйте перед каждым выпуском. Сумму доставки добавляем один раз.']];
 rows.forEach(([l,v,h],i)=>{let n=i+5;val(sh,'B'+n,l);val(sh,'C'+n,n===13&&v?Date.parse(v)/86400000+25569:v);span(sh,'D'+n+':I'+n,h);fmt(sh,'B'+n).rowHeight=32;box(sh,'D'+n+':I'+n)});
 box(sh,'B5:C13');fmt(sh,'B5:B13').font.bold=true;num(sh,'C11',rub);num(sh,'C12','@');num(sh,'C13',day);
 drop(sh,'C5',['Самовывоз','ПЭК','КИТ','СДЭК','Тариф вручную']);drop(sh,'C8',['Терминал — терминал','Адрес — терминал','Терминал — адрес','Адрес — адрес']);drop(sh,'C9',['NOMAD','Вручную']);
 fmt(sh,'A14').rowHeight=8;
 putrow(sh,15,['Тип места','Мест, шт.','Длина, мм','Ширина, мм','Высота, мм','Масса места, кг','Объём, м³','Масса, кг']);
 fmt(sh,'A15').rowHeight=32;val(sh,'B16','Коробка NOMAD');
 const sum=c=>`SUMIF('Позиции'!$B$7:$B$86,B${c},'Позиции'!$C$7:$C$86)`;
 fx(sh,'C16',`IF(OR(C5="Самовывоз",C9<>"NOMAD"),"",IF(AND(COUNT('Позиции'!I7:I86)=2,${sum(35)}>0,${sum(36)}=${sum(35)}*C36/C35),${sum(35)}/C35,"Проверьте состав"))`);
 for(let c of ['D','E','F','G'])fx(sh,c+'16',`IF(COUNT(C16)=1,${c}35,"")`);
 if(d.manual?.length)sh.getRange('C17:G'+(16+d.manual.length)).values=d.manual;
 for(let i=17;i<=26;i++)val(sh,'B'+i,'Вручную '+(i-16));
 let results=[];
 for(let i=16;i<=26;i++){
   const off=i===16?'COUNT(C16)=0':`OR($C$5="Самовывоз",$C$9<>"Вручную",COUNTA(C${i}:G${i})=0)`;
   results.push([`=IF(${off},"",IF(AND(COUNT(C${i}:G${i})=5,MIN(C${i}:G${i})>0,INT(C${i})=C${i}),C${i}*D${i}*E${i}*F${i}/1000000000,"Заполните"))`,`=IF(COUNT(H${i})=1,C${i}*G${i},"")`]);
 }
 sh.getRange('H16:I26').formulas=results;
 val(sh,'B27','Итого по партии');fx(sh,'C27','IF(OR(C5="Самовывоз",COUNTIF(H16:H26,"Заполните")>0,COUNT(H16:H26)=0),"",IF(C9="NOMAD",C16,SUM(C17:C26)))');
 for(let c of ['H','I'])fx(sh,c+'27',`IF(C27="","",SUM(${c}16:${c}26))`);
 num(sh,'H16:H27','0.0000');num(sh,'I16:I27','#,##0.00');fmt(sh,'C16:I27').horizontalAlignment='right';box(sh,'B15:I27');head(sh,'B15:I15');fmt(sh,'B27:I27').font.bold=true;fmt(sh,'B27:I27').borders={top:mid};
 val(sh,'B29','К расчёту, руб.');val(sh,'B30','За место, руб.');
 let valid='FALSE';
 if(auto&&r.amount){
   let checks=['C5','C6','C7','C8','C9','C10','C11','C12','C13',...Array.from({length:11},(_,i)=>'CDEFG'.split('').map(c=>c+(i+16))).flat()];
   let data=[d.transport,d.origin,d.destination,d.scheme,d.pack,r.carrier,r.amount/100,r.days,Date.parse(r.rated)/86400000+25569,...(d.pack==='NOMAD'?[r.count,...pack.dims]:['','','','','']),...(d.manual||[]).flat()];
   valid='AND('+checks.map((addr,i)=>addr+'='+(typeof data[i]==='number'?data[i]:'"'+String(data[i]??'').replaceAll('"','""')+'"')).join(',')+')';
 }
 fx(sh,'C29',`IF(C5="Самовывоз",0,IF(OR(C6="",C7="",C8="",COUNT(C27)=0),"Проверьте груз",IF(OR(C5="ПЭК",C5="КИТ",C5="СДЭК"),IF(${valid},C11,"Запросите тариф"),IF(AND(C5="Тариф вручную",C10<>"",COUNT(C11,C13)=2,C11>0),C11,"Укажите тариф"))))`);
 fx(sh,'C30','IF(AND(COUNT(C29)=1,COUNT(C27)=1),ROUND(C29/C27,2),"")');num(sh,'C29:C30',rub);box(sh,'B29:C30');fmt(sh,'B29:C30').font.bold=true;
 span(sh,'D29:I29','Сумма по тарифу ТК ориентировочная. Заявка на перевозку не создаётся.');span(sh,'D30:I30','Вручную вводите сумму за все места, включая нужные услуги.');
 span(sh,'B33:I33','База упаковок. Тестовый комплект NOMAD в одной коробке');head(sh,'B33:I33');
 putrow(sh,34,['Артикул','Штук в коробке','Длина, мм','Ширина, мм','Высота, мм','Масса, кг','Объём, м³','Коробок']);
 putrow(sh,35,[Object.keys(pack.parts)[0],1,...pack.dims]);putrow(sh,36,[Object.keys(pack.parts)[1],2]);
 fx(sh,'H35','D35*E35*F35/1000000000');num(sh,'H35','0.000');val(sh,'I35',1);
 box(sh,'B34:I36');head(sh,'B34:I34');fmt(sh,'A34').rowHeight=34;
 span(sh,'B37:I37','Размеры и масса относятся к общей коробке с одной партой и двумя стульями. Для других размеров выберите «Вручную».');fmt(sh,'B37').rowHeight=31;
 fmt(sh,'A28').rowHeight=7;fmt(sh,'A31:A32').rowHeight=6;
 if(r.carrier==='ПЭК'&&r.services?.auto){
   span(sh,'B39:I39','ПЭК. Расчёт на дату выпуска для маршрута '+r.route);head(sh,'B39:I39');
   for(let [i,l,price] of [[40,'Перевозка',r.services.auto],[41,'Забор с адреса',r.services.take],[42,'Доставка до адреса',r.services.deliver]]){
      val(sh,'B'+i,l);if(price)val(sh,'C'+i,price/100);
   }
   span(sh,'D40:I40','Тариф за всю партию между терминалами, руб.');
   span(sh,'D41:I41','Доплата за забор в городе отправления, руб.');
   span(sh,'D42:I42','Доплата за развоз в городе получения, руб.');
   span(sh,'B43:I43','Адресные услуги учитываются по выбранной схеме. В КП попадает только итог из C29.');
   fmt(sh,'B39:I43').font=font;fmt(sh,'B39:I39').font.bold=true;fmt(sh,'B39:I43').rowHeight=24;fmt(sh,'B39:I43').verticalAlignment='center';
   box(sh,'B40:C42');for(let i=40;i<=42;i++)box(sh,'D'+i+':I'+i);num(sh,'C40:C42',rub);
 }
}


function order(sh,d){
 setup(sh,'A1:D34',[2,29,56,59],'Коммерческое предложение TROYA');
 fmt(sh,'A3').rowHeight=32;val(sh,'C3',d.num?d.num+'   '+(d.rev?'Редакция '+d.rev:''): 'Номер присвоится при выпуске');
 val(sh,'D3',d.test?'Режим «Пример». Клиенту передавайте только PDF.':'Клиенту передавайте только PDF. Образец на листе «Бланк КП».');
 const fields=[
 [6,'Компания','company','Укажите наименование получателя для печати.'],[7,'Контактное лицо','contact','Кому адресовано предложение.'],[8,'Телефон','phone','Для внутреннего реестра.'],[9,'Электронная почта','email','Для внутреннего реестра.'],[10,'ИНН или БИН','inn','Если указан, помогает различать одноимённые компании.'],[11,'Город','city','Город получателя. Маршрут задайте на листе «Доставка».'],[12,'Предмет КП','subject','Короткое название проекта для клиента.'],[13,'Запрос клиента','need','Для внутреннего использования. Можно вставить описание потребности.'],
 [15,'Дата КП','date','Оставьте пустой для даты выпуска.'],[16,'Срок действия, дней','days','Укажите количество календарных дней с даты выпуска.'],[17,'Оплата','pay','Условия оплаты для клиента.'],[18,'Срок готовности','term','Срок от согласованного события, например оплаты.'],[19,'Передача товара','delivery','При самовывозе укажите место отгрузки. При доставке укажите дополнительные условия.'],[20,'Гарантия','warranty','Оставьте пустым, если условия ещё не согласованы.'],[21,'Примечание','comment','Дополнительный текст для клиента.'],
 [23,'Поставщик','seller','Проверьте юридическое наименование перед выпуском.'],[24,'Представитель','sellercontact','Фамилия, имя или подразделение.'],[25,'Телефон или почта','reply','Контакт для ответа по предложению.'],[26,'Реквизиты поставщика','details','При необходимости добавьте ИНН, БИН или адрес.']];
 for(let [n,name,key,h] of fields){
   val(sh,'B'+n,name);let v=d[key]||({seller:'Демо-поставщик',sellercontact:'Технический отдел'})[key];
   if(key==='date'&&v)v=Date.parse(v)/86400000+25569;
   val(sh,'C'+n,v);val(sh,'D'+n,h);
   let hgt=[13,17,18,19,20,21,26].includes(n)?45:31;
   fmt(sh,'B'+n).rowHeight=Math.max(hgt,Math.ceil(String(v||'').length/41)*15+5);
 }
 for(let [n,l] of [[5,'1. Заказчик'],[14,'2. Условия предложения'],[22,'3. Поставщик'],[27,'4. Стоимость в рублях']]){
   span(sh,'B'+n+':D'+n,l);head(sh,'B'+n+':D'+n);fmt(sh,'B'+n).horizontalAlignment='left';
 }
 num(sh,'C8:C10','@');num(sh,'C15',day);num(sh,'C25','@');
 val(sh,'B28','Мебель с НДС 22%');fx(sh,'C28',"'Позиции'!E5");val(sh,'D28','На листе «Позиции» укажите код и количество.');
 val(sh,'B29','Доставка');fx(sh,'C29',"'Доставка'!C29");val(sh,'D29','Выберите способ расчёта на листе «Доставка».');
 val(sh,'B30','Итого, руб.');fx(sh,'C30','IF(C28="","",IF(COUNT(C28:C29)=2,SUM(C28:C29),"Расчёт не завершён"))');
 val(sh,'D30','Сохраните книгу и нажмите «Рассчитать» в программе.');
 num(sh,'C28:C30',rub);fmt(sh,'C28:C30').horizontalAlignment='right';fmt(sh,'B30:C30').font.bold=true;
 for(let a of ['B6:D13','B15:D21','B23:D26','B28:D30'])box(sh,a);
 fmt(sh,'B28:D30').rowHeight=31;
 val(sh,'B31','Режим');val(sh,'C31',d.test?'Пример':'Рабочее КП');val(sh,'D31','Тестовые документы хранятся отдельно.');box(sh,'B31:D31');drop(sh,'C31',['Рабочее КП','Пример']);
 for(let i=0;i<2;i++){val(sh,'B'+(33+i),i?'Дополнительный прайс':'Основной прайс');span(sh,'C'+(33+i)+':D'+(33+i),books[i])}
 fmt(sh,'B33:D34').rowHeight=26;
}
async function build(d,dest,verify){
 const w=Workbook.create({defaultFont:'Arial'});w.calculationSettings={...w.calculationSettings,mode:'auto'};
 const [o,p,s,c,bl]=['Заявка','Позиции','Доставка','Каталог','Бланк КП'].map(t=>w.worksheets.add(t));
 catalog(c);positions(p,d);shipping(s,d);order(o,d);await letter(bl,d);w.recalculate();
 console.log('calc',o.getRange('C28:C30').values,s.getRange('C27:I27').values,p.getRange('D7:J7').values);
 const output=await SpreadsheetFile.exportXlsx(w);await output.save(dest);
 if(!verify)return;
 let rr=await SpreadsheetFile.importXlsx(await FileBlob.load(dest));
 for(let [sh,area] of [[o,'B28:D31'],[p,'B5:J10'],[s,'B27:I30'],[c,'A1:J3'],[bl,'B9:F14']]){
   const check=await rr.inspect({kind:'table',range:sh.name+'!'+area,include:'values,formulas',tableMaxRows:6,tableMaxCols:10,maxChars:1150});console.log(check.ndjson);
 }
 let problems=await rr.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:12},maxChars:950});console.log(problems.ndjson);
 for(let [sh,area] of [[o,'A1:D34'],[p,'A1:J11'],[s,'A1:I43'],[c,'A1:J7'],[bl,'A1:F23']]){
   const img=await w.render({sheetName:sh.name,range:area,scale:1,format:'png'});
   await fs.writeFile(path.join(path.dirname(dest),sh.name+'.png'),new Uint8Array(await img.arrayBuffer()));
 }
}
const dest=process.argv[3];
await build({test:true},dest,process.argv.includes('--verify'));

async function letter(sh,d){
 const count=80,n=10+count;
 setup(sh,'A1:F'+(n+11),[2,22,43,12,17,20]);
 span(sh,'B2:F2','TROYA');fmt(sh,'B2').font={...font,size:16,bold:true};
 fmt(sh,'A1').rowHeight=5;fmt(sh,'A2').rowHeight=35;
 span(sh,'B3:C3','Коммерческое предложение');fmt(sh,'B3:C3').font={...font,size:16,bold:true};
 span(sh,'D3:F3','');fx(sh,'D3',`IF('Заявка'!C31="Пример","ТЕСТОВЫЙ ПРИМЕР","")`);
 fmt(sh,'D3:F3').font.bold=true;fmt(sh,'D3:F3').horizontalAlignment='right';fmt(sh,'B3').rowHeight=30;
 span(sh,'B4:C4','');fx(sh,'B4',`'Заявка'!C3`);val(sh,'D4','Дата');span(sh,'E4:F4','');fx(sh,'E4',`IF('Заявка'!C15="","При выпуске",'Заявка'!C15)`);num(sh,'E4',day);
 function field(i,l,key,h=24){
    val(sh,'B'+i,l);fmt(sh,'B'+i).font.bold=true;span(sh,'C'+i+':F'+i,'');
    fx(sh,'C'+i,`IF('Заявка'!C${key}="","",'Заявка'!C${key})`);fmt(sh,'B'+i).rowHeight=h;
 }
 field(5,'Заказчик',6,30);field(6,'Контактное лицо',7);field(7,'Предмет КП',12,32);
 span(sh,'B8:F8','');fx(sh,'B8',`IF(COUNTA('Позиции'!B7:B86)>COUNT('Позиции'!I7:I${6+count}),"Запустите «Подготовить КП» для полного расчёта всех позиций.",IF('Заявка'!C28="","","Цены на мебель указаны в рублях с НДС 22%."))`);
 putrow(sh,9,['Артикул','Наименование и размеры','Кол-во','Цена, руб.','Сумма, руб.']);
 for(let i=10;i<n;i++){
    let p=i-3;
    fx(sh,'B'+i,`IF('Позиции'!D${p}<>"Готово","",IF(INDEX('Каталог'!$B$2:$B$5001,'Позиции'!J${p})=0,"",INDEX('Каталог'!$B$2:$B$5001,'Позиции'!J${p})))`);
    fx(sh,'C'+i,`IF('Позиции'!D${p}<>"Готово","",'Позиции'!E${p}&IF('Позиции'!F${p}="","",", "&'Позиции'!F${p})&" ("&'Позиции'!G${p}&")")`);
    for(let [col,src] of [['D','C'],['E','H'],['F','I']])fx(sh,col+i,`IF('Позиции'!D${p}<>"Готово","",'Позиции'!${src}${p})`);
 }
 fmt(sh,'B10:F'+(n-1)).rowHeight=55;fmt(sh,'D10:F'+(n+2)).horizontalAlignment='right';
 num(sh,'E10:F'+(n-1),rub);box(sh,'B9:F'+(n-1));head(sh,'B9:F9');
 for(let k=0;k<3;k++){
    let a=n+k;span(sh,'B'+a+':E'+a,['Мебель с НДС 22%, руб.','Доставка, руб.','Итого, руб.'][k]);
    box(sh,'B'+a+':E'+a);box(sh,'F'+a);
    fx(sh,'F'+a,`IF(OR(COUNT('Позиции'!I7:I${6+count})<>COUNTA('Позиции'!B7:B86),COUNT('Заявка'!C${28+k})=0,COUNTA('Позиции'!B7:B86)=0),"",'Заявка'!C${28+k})`);
 }
 num(sh,'F'+n+':F'+(n+2),rub);fmt(sh,'B'+(n+2)+':F'+(n+2)).font.bold=true;
 val(sh,'B'+(n+3),'Доставка');span(sh,'C'+(n+3)+':F'+(n+3),'');fx(sh,'C'+(n+3),`IF('Доставка'!C5="Самовывоз","Самовывоз",'Доставка'!C10&"  "&'Доставка'!C6&" — "&'Доставка'!C7&", "&'Доставка'!C8)`);
 field(n+4,'Передача товара',19,31);field(n+5,'Оплата',17,31);field(n+6,'Готовность',18,31);field(n+7,'Срок действия, дней',16);field(n+8,'Поставщик',23);field(n+9,'Контакты',25);
 fmt(sh,'B'+(n+3)).font.bold=true;
 sh.printLayout={...sh.printLayout,orientation:'portrait',fitToWidth:1,fitToHeight:count<=6?1:0};
}
