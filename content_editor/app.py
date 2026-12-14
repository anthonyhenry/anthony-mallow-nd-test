"""Standalone Archie content editor. Run with python -m content_editor.app."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from copy import deepcopy
from datetime import datetime
import json, io, shutil, os, tempfile
from ruamel.yaml import YAML
from ruamel.yaml.scalarstring import LiteralScalarString

yaml = YAML()
yaml.preserve_quotes = True
yaml.width = 4096
yaml.indent(mapping=2, sequence=4, offset=2)

def dump(value):
    s = io.StringIO(); yaml.dump(value,s); return s.getvalue()

def parse(value):
    return yaml.load(value)

class Editor:
    def __init__(self, root):
        self.root=root; self.folder=None; self.docs={}; self.original={}; self.fields=[]; self.current=None; self.section='Overview'; self.items=[]
        root.title('Ludexra — Narrative Content Editor'); root.geometry('1180x800'); root.minsize(800,550)
        style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',padding=7); style.configure('Heading.TLabel',font=('Segoe UI',18,'bold'))
        bar=ttk.Frame(root,padding=8); bar.pack(fill='x')
        for label,fn in [('Open episode',self.open),('Save all',self.save),('Reload',self.reload),('Validate',self.validate)]: ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
        self.pathlabel=ttk.Label(bar,text='Open a folder containing main.yaml'); self.pathlabel.pack(side='left',padx=12)
        body=ttk.Panedwindow(root,orient='horizontal'); body.pack(fill='both',expand=True)
        nav=ttk.Frame(body,padding=10); body.add(nav,weight=0)
        ttk.Label(nav,text='CONTENT').pack(anchor='w',pady=8)
        for name in ['Overview','Characters','Locations','Game State','Global Prompt','Spans','Audio Clips','Raw Data']:
            ttk.Button(nav,text=name,command=lambda n=name:self.navigate(n)).pack(fill='x',pady=3)
        right=ttk.Frame(body,padding=10); body.add(right,weight=1)
        self.heading=ttk.Label(right,text='Overview',style='Heading.TLabel'); self.heading.pack(anchor='w')
        self.selector=ttk.Frame(right); self.selector.pack(fill='x',pady=8)
        self.combo=ttk.Combobox(self.selector,state='readonly'); self.combo.pack(side='left',fill='x',expand=True); self.combo.bind('<<ComboboxSelected>>',self.select)
        for label,fn in [('Add',self.add),('Duplicate',self.duplicate),('Delete',self.delete)]: ttk.Button(self.selector,text=label,command=fn).pack(side='left',padx=2)
        self.canvas=tk.Canvas(right,highlightthickness=0); scroll=ttk.Scrollbar(right,orient='vertical',command=self.canvas.yview); scroll.pack(side='right',fill='y'); self.canvas.pack(fill='both',expand=True); self.canvas.configure(yscrollcommand=scroll.set)
        self.form=ttk.Frame(self.canvas,padding=8); self.win=self.canvas.create_window((0,0),window=self.form,anchor='nw'); self.form.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all'))); self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width))
        self.status=ttk.Label(root,text='Ready',padding=6); self.status.pack(fill='x'); root.protocol('WM_DELETE_WINDOW',self.close); root.bind('<Control-s>',lambda e:self.save())
        self.render()
    def open(self):
        if not self.confirm(): return
        p=filedialog.askdirectory(title='Select episode folder (contains main.yaml)')
        if p: self.load(Path(p))
    def load(self,p):
        try:
            paths=[p/'main.yaml',p/'places.json']+sorted((p/'spans').glob('*.yaml'))+sorted((p/'spans').glob('*.yml'))
            raw={str(f.relative_to(p)).replace('\\','/'):f.read_text(encoding='utf-8') for f in paths}
            docs={k:json.loads(v) if k.endswith('.json') else parse(v) for k,v in raw.items()}
            if not all(isinstance(v,dict) for v in docs.values()): raise ValueError('Each file must contain a mapping.')
        except Exception as e: messagebox.showerror('Load failed',str(e)); return
        self.folder=p; self.docs=docs; self.original=raw; self.baseline={k:dump(v) for k,v in docs.items()}; self.pathlabel.config(text=str(p)); self.current=None; self.fields=[]; self.navigate('Overview',False)
    def reload(self):
        if self.folder and self.confirm(): self.load(self.folder)
    def dirty(self): return bool(self.folder and {k:dump(v) for k,v in self.docs.items()}!=self.baseline)
    def confirm(self):
        if not self.commit(): return False
        if not self.dirty(): return True
        a=messagebox.askyesnocancel('Unsaved changes','Save changes before continuing?')
        return False if a is None else self.save() if a else True
    def close(self):
        if self.confirm(): self.root.destroy()
    def navigate(self,name,commit=True):
        if commit and not self.commit(): return
        self.section=name; self.current=None; self.render()
    def select(self,e=None):
        idx=self.combo.current()
        if not self.commit():
            if self.current in self.items: self.combo.current(self.items.index(self.current))
            return
        if idx>=0: self.current=self.items[idx]; self.render()
    def records(self):
        m=self.docs['main.yaml']; s=self.section
        if s=='Characters': return [(str(i),x.get('id',str(i)),x) for i,x in enumerate(m.get('characters',[]))]
        if s=='Locations': return [(k,k,v) for k,v in self.docs['places.json'].items()]
        if s=='Game State': return [(k,k,v) for k,v in m.get('context',{}).items()]
        if s=='Spans': return [((f,i),f+' / '+str(n.get('id',i)),n) for f,d in self.docs.items() if f.startswith('spans/') for i,n in enumerate(d.get('nodes',[]))]
        if s=='Raw Data': return [(k,k,v) for k,v in self.docs.items()]
        return []
    def field(self,obj,key,kind='yaml',label=None,rows=5):
        ttk.Label(self.form,text=label or key,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(10,3))
        value=obj.get(key); present=key in obj
        if kind=='bool':
            w= tk.StringVar(value='true' if value is True else 'false' if value is False else ''); ttk.Combobox(self.form,textvariable=w,values=['','true','false'],state='readonly').pack(fill='x'); get=w.get
        elif kind=='line':
            w=ttk.Entry(self.form); w.insert(0,'' if value is None else str(value)); w.pack(fill='x'); get=w.get
        else:
            w=tk.Text(self.form,height=rows,wrap='word' if kind!='yaml' else 'none',undo=True,font=('Consolas',11)); w.pack(fill='x'); w.insert('1.0', '' if not present else (str(value) if kind=='text' else '\n'.join(map(str,value or [])) if kind=='list' else dump(value))); get=lambda w=w:w.get('1.0','end-1c')
        self.fields.append((obj,key,kind,get,get(),present))
    def commit(self):
        changes=[]
        try:
            for obj,key,kind,get,old,present in self.fields:
                raw=get()
                if raw==old: continue
                if kind=='yaml': value=parse(raw) if raw.strip() else None
                elif kind=='bool': value={'true':True,'false':False,'':None}[raw]
                elif kind=='list': value=[x.strip() for x in raw.splitlines() if x.strip()]
                elif kind=='text': value=LiteralScalarString(raw) if '\n' in raw else raw
                else: value=raw
                if obj is self.docs and not isinstance(value,dict): raise ValueError('Raw file must be a mapping')
                changes.append((obj,key,value,kind,raw))
        except Exception as e: messagebox.showerror('Invalid field',str(e)); return False
        for obj,key,value,kind,raw in changes:
            if not raw.strip() and kind in ('yaml','bool') and obj is not self.docs: obj.pop(key,None)
            else: obj[key]=value
        self.fields=[(o,k,t,g,g(),k in o) for o,k,t,g,old,p in self.fields]; return True
    def render(self):
        for w in self.form.winfo_children(): w.destroy()
        self.fields=[]; self.heading.config(text=self.section); self.canvas.yview_moveto(0)
        if not self.folder: self.selector.pack_forget(); ttk.Label(self.form,text='Open your Archie episode folder to begin.').pack(); return
        m=self.docs['main.yaml']; s=self.section; records=self.records(); self.items=[r[0] for r in records]
        if s in ['Characters','Locations','Game State','Spans','Raw Data']:
            self.selector.pack(fill='x',pady=8,before=self.canvas); self.combo['values']=[r[1] for r in records]
            if not records: self.combo.set(''); return
            if self.current not in self.items: self.current=self.items[0]
            self.combo.current(self.items.index(self.current)); obj=records[self.items.index(self.current)][2]
        else: self.selector.pack_forget()
        if s=='Overview':
            ttk.Label(self.form,text=f"{len(m.get('characters',[]))} characters  •  {len(self.docs['places.json'])} locations  •  {sum(k.startswith('spans/') for k in self.docs)} spans").pack(anchor='w')
            for k in ['name','slug','adventure','default_character']: self.field(m,k,'line')
            for k in ['stages','nodes']: self.field(m,k,'yaml',rows=7)
        elif s=='Global Prompt': self.field(m,'prompt','text',rows=26)
        elif s=='Audio Clips': self.field(m,'audio_clips','list',rows=22)
        elif s=='Characters':
            self.field(obj,'id','line'); self.field(obj,'prompt','text',rows=16); self.field(obj,'voice','yaml',rows=8)
            for k in obj:
                if k not in ['id','prompt','voice']: self.field(obj,k)
        elif s=='Locations':
            for k in ['name','transition','sound','sound_file']: self.field(obj,k,'line')
            self.field(obj,'you_see','list'); self.field(obj,'character','yaml',rows=9); self.field(obj,'leads','yaml'); self.field(obj,'clue','text'); self.field(obj,'decorations','list'); self.field(obj,'next','list')
            for k in obj:
                if k not in ['name','transition','sound','sound_file','you_see','character','leads','clue','decorations','next']: self.field(obj,k)
        elif s=='Game State':
            self.field(obj,'type','text'); self.field(obj,'description','text'); self.field(obj,'default'); self.field(obj,'source','line')
        elif s=='Spans':
            for k in ['id','next','if']: self.field(obj,k,'line')
            for k in ['say','prompt','run']: self.field(obj,k,'text',rows=8)
            for k in ['take_turn','interruptible']: self.field(obj,k,'bool')
            for k in ['transitions','on','context_updates','max_turns','examples']: self.field(obj,k,'yaml',rows=6)
            for k in obj:
                if k not in ['id','next','if','say','prompt','run','take_turn','interruptible','transitions','on','context_updates','max_turns','examples']: self.field(obj,k)
        elif s=='Raw Data': self.field(self.docs,self.current,'yaml',rows=32)
    def collection(self):
        m=self.docs['main.yaml']; s=self.section
        if s=='Characters': return m.setdefault('characters',[])
        if s=='Locations': return self.docs['places.json']
        if s=='Game State': return m.setdefault('context',{})
        if s=='Spans':
            f=self.current[0] if self.current else next((k for k in self.docs if k.startswith('spans/')),None)
            return self.docs[f].setdefault('nodes',[]) if f else None
    def add(self,copy=False):
        if not self.folder or not self.commit(): return
        c=self.collection()
        if c is None: return
        name=simpledialog.askstring('New ID','Enter a unique ID:')
        if not name or not name.strip(): return
        name=name.strip(); s=self.section
        if isinstance(c,list):
            if any(x.get('id')==name for x in c): messagebox.showerror('Duplicate','ID already exists'); return
            item=deepcopy(c[int(self.current[1] if s=='Spans' else self.current)]) if copy and self.current is not None else {'id':name}
            item['id']=name; c.append(item); self.current=(self.current[0] if self.current else next(k for k in self.docs if k.startswith('spans/')),len(c)-1) if s=='Spans' else str(len(c)-1)
        else:
            if name in c: messagebox.showerror('Duplicate','ID already exists'); return
            c[name]=deepcopy(c[self.current]) if copy and self.current in c else ({'type':'str','default':''} if s=='Game State' else {'name': name,'transition': name.upper(),'sound': '','sound_file': '','you_see': [],'character': {},'leads': {},'clue': '','decorations': [],'next': []}); self.current=name
        if s == 'Locations':
            # Connect the new location to every existing location.
            c[name]['next'] = [
                location_id for location_id in c
                if location_id != name
            ]

            # Connect every existing location to the new location.
            for location_id, location in c.items():
                if location_id != name:
                    destinations = location.setdefault('next', [])

                    if name not in destinations:
                        destinations.append(name)
        self.render()
    def duplicate(self): self.add(True)
    def delete(self):
        if not self.folder or not self.commit() or self.current is None:
            return

        c = self.collection()

        if c is None:
            return

        if self.section == 'Locations':
            warning = (
                'Delete selected location?\n\n'
                'This location will also be removed from the '
                'next lists of all other locations.\n\n'
                'References in YAML files will not be updated.'
            )
        else:
            warning = (
                'Delete selected record? '
                'References will not be updated automatically.'
            )

        if not messagebox.askyesno('Delete', warning):
            return

        if self.section == 'Locations':
            deleted_id = self.current

            # Delete the selected location.
            del c[deleted_id]

            # Remove references from all remaining locations.
            for location in c.values():
                location['next'] = [
                    destination
                    for destination in location.get('next', [])
                    if destination != deleted_id
                ]

        elif isinstance(c, list):
            del c[int(
                self.current[1]
                if self.section == 'Spans'
                else self.current
            )]

        else:
            del c[self.current]

        self.current = None
        self.render()
    def issues(self):
        m=self.docs['main.yaml']; loc=self.docs['places.json']; issues=[]; ids=[x.get('id') for x in m.get('characters',[])]; known=set(ids)
        if None in known or len(ids)!=len(known): issues.append('Missing or duplicate character IDs')
        if m.get('default_character') not in known: issues.append('Unknown default character')
        for k,v in loc.items():
            if v.get('character',{}).get('id') not in known: issues.append(f'{k}: unknown resident')
            for dest in v.get('next',[]):
                if dest not in loc: issues.append(f'{k}: unknown destination {dest}')
        for n in m.get('nodes',[]):
            if 'include' in n and n['include'] not in self.docs: issues.append('Missing span: '+n['include'])
        for f,d in self.docs.items():
            if not f.startswith('spans/'): continue
            nodes=d.get('nodes',[]); ids=[n.get('id') for n in nodes]; known_nodes=set(ids)|{'exit'}
            if None in ids or len(set(ids))!=len(ids): issues.append(f'{f}: missing or duplicate node IDs')
            for n in nodes:
                for target in ([n['next']] if 'next' in n else [])+list(n.get('transitions',{}).values()):
                    if target not in known_nodes: issues.append(f'{f}/{n.get("id")}: unknown target {target}')
        return issues
    def validate(self):
        if not self.folder or not self.commit(): return
        try: issues=self.issues()
        except Exception as e: issues=[str(e)]
        messagebox.showinfo('Validation','\n'.join(issues) if issues else 'No basic reference issues found. Runtime behavior still requires playtesting.')
    def save(self):
        if not self.folder or not self.commit(): return False
        try:
            issues=self.issues()
            if issues and not messagebox.askyesno('Validation warnings','\n'.join(issues)+'\n\nSave anyway?'): return False
            changed={k:v for k,v in self.docs.items() if dump(v)!=self.baseline.get(k)}
            if not changed: self.status.config(text='No changes to save'); return True
            outputs={k:json.dumps(v,ensure_ascii=False,indent=2)+'\n' if k.endswith('.json') else dump(v) for k,v in changed.items()}
            for k in outputs:
                p=self.folder/k
                if p.read_text(encoding='utf-8')!=self.original[k]: raise ValueError(f'{k} changed on disk. Reload before saving.')
            backup=self.folder.parent/(self.folder.name+'_editor_backups')/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            for k in outputs:
                p=self.folder/k; b=backup/k; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
            for k,v in outputs.items():
                p=self.folder/k
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,delete=False) as t: t.write(v); tmp=t.name
                os.replace(tmp,p); self.original[k]=p.read_text(encoding='utf-8'); self.baseline[k]=dump(self.docs[k])
            self.status.config(text=f'Saved {len(outputs)} file(s). Backup: {backup}'); return True
        except Exception as e: messagebox.showerror('Save failed',str(e)); return False

def main():
    root=tk.Tk(); Editor(root); root.mainloop()
if __name__=='__main__': main()
