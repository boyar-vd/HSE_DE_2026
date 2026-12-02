from pathlib import Path
import json,hashlib,copy
from datetime import date,timedelta
r=Path(__file__).resolve().parents[1];out=r/'data'
# Генерируем три полных среза маркетингового календаря.
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def generate():
 products=[dict(product_id=f'SKU{i:04}',name=f'Продукт {i}',category=['Напитки','Молочные продукты','Бакалея','Снеки'][i%4],brand=f'Бренд {i%30:02}') for i in range(1,1201)]
 retailers=[dict(retailer_id=f'R{i:03}',name=f'Сеть {i:02}',region=['Москва','Казань','Тверь','Сочи'][i%4]) for i in range(1,41)]
 mechanics=[dict(mechanic_id='M01',name='Комбо продуктов',min_products='3'),dict(mechanic_id='M02',name='Пара продуктов',min_products='2'),dict(mechanic_id='M03',name='Скидка на продукт',min_products='1')]
 promos=[]
 for i in range(1,6001):
  k=(i-1)%3;start=date(2026,12,1)+timedelta(days=i%30)
  promos.append(dict(promo_id=f'P{i:05}',promo_name=f'Промо {i:05}',status='planned' if i==1 or i%5==0 else 'approved',retailer_id=f'R{1+i%40:03}',start_date=str(start),end_date=str(start+timedelta(days=6)),mechanic_id=f'M{k+1:02}',discount_percent=str([15,10,20][k]),last_modified_date='2026-11-23T05:00:00Z',products=[f'SKU{1+(i*7+j)%1200:04}' for j in range([3,2,1][k])]))
 summary=[]
 for n in range(1,4):
  if n==2:
   p=promos[0];p.update(status='approved',discount_percent='20',last_modified_date='2026-11-24T05:00:00Z');p['products'][0]='SKU1200'
   promos[1].update(start_date='2026-12-10',end_date='2026-12-18',last_modified_date='2026-11-24T05:00:00Z')
   promos=[p for p in promos if p['promo_id']!='P00003']
   for i in range(6001,6007):
    q=copy.deepcopy(promos[10]);q.update(promo_id=f'P{i:05}',promo_name=f'Промо {i:05}',last_modified_date='2026-11-24T05:00:00Z');promos.append(q)
   products[0]['category']='Здоровое питание'
  if n==3:
   promos[0].update(status='cancelled',mechanic_id='M02',last_modified_date='2026-11-25T05:00:00Z');promos[0]['products']=promos[0]['products'][:2]
   promos=[p for p in promos if p['promo_id']!='P00004']
  rows=[]
  for p in promos:
   for sku in p['products']:rows.append({**{k:v for k,v in p.items() if k!='products'},'product_id':sku,'bundle_size':str(len(p['products']))})
  folder=out/f'snapshot_{n:03}';folder.mkdir(exist_ok=True);sid=f'calendar_{n:03}';stamp=f'2026-11-{22+n}T06:00:00Z'
  manifest=dict(snapshot_id=sid,as_of=stamp,mode='full',complete=True,files={})
  for name,records in dict(calendar=promos,products=products,retailers=retailers,mechanics=mechanics).items():
   path=folder/f'{name}.json';dump(path,dict(snapshot_id=sid,as_of=stamp,records=records));manifest['files'][path.name]=dict(count=len(records),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
  dump(folder/'manifest.json',manifest);summary.append(dict(package=f'snapshot_{n:03}',snapshot_id=sid,promos=len(promos),pairs=len(rows)));print(summary[-1])
 (out/'expected_counts.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':generate()
