from pathlib import Path
import csv, xlsxwriter as x
d=Path(__file__).parent
book=x.Workbook(d/'Orbit-usage.xlsx')
def fmt(**kw):
 return book.add_format(dict(font_name='Calibri',font_size=11,font_color='#183549')|kw)
title=fmt(bg_color='#113349',bold=True,font_size=16,font_color='white',valign='vcenter')
hdr=fmt(bg_color='#06756D',bold=True,font_color='white',valign='vcenter',text_wrap=True)
note=fmt(font_color='#506477',text_wrap=True,valign='vcenter')
plain=fmt()
fnum=fmt(num_format='#,##0.00')
money=fmt(num_format='"$"#,##0.00')
integer=fmt(num_format='#,##0')
clock=fmt(num_format='[h]:mm:ss')
def read(name):
 return list(csv.reader((d/(name+'.csv')).open()))
summary=read('summary')[1:];tokens=int(summary[-1][-1])
def sheet(name,widths,label):
 w=book.add_worksheet(name);w.hide_gridlines(2);w.set_landscape();w.fit_to_pages(1,0);w.set_zoom(90)
 for j,v in enumerate(widths):w.set_column(j,j,v)
 w.merge_range(0,0,0,len(widths)-1,label,title);w.set_row(0,36)
 return w
def message(w,row,n,s,h=32):
 w.merge_range(row,0,row,n-1,s,note);w.set_row(row,h)
def heading(w,row,items):
 w.write_row(row,0,items,hdr);w.set_row(row,31)
w=sheet('Project',[26,17,18,16,12,20,21],'Orbit 01–03    /    Work reconstructed from engineering files')
message(w,1,7,'Active windows omit gaps above five minutes. Tool coverage includes only timed openEMS solves, Blender renders and KiCad STEP and image exports. It excludes undated commands and many other operations.')
message(w,2,7,'Token counts cover inserted and replaced source lines, including documentation. API calls, model inputs, cache hits and true output totals were unavailable. The last column prices the text alone at the selected output rate.')
def head(i):heading(w,i,['Phase or category','Active window','Logged tools, overlap removed','Timer sum','Timers','Changed text tokens','Text-only USD'])
def row(i,idx):
 name,a,b,c,n,t=summary[idx];w.write(i,0,('Revision ' if idx in range(4) else '')+name,plain)
 for j,val in enumerate([a,b,c],1):w.write(i,j,float(val)/86400,clock) if float(val) else w.write(i,j,'Unknown',note)
 w.write(i,4,int(n),integer);w.write(i,5,int(t),integer)
 w.write_formula(i,6,f'=F{i+1}*Scenario!$B$7/1000000',money,int(t)*50/1e6)
head(4)
for i in range(4):row(5+i,i)
row(9,-1)
head(11)
for i in range(7):row(12+i,4+i)
message(w,20,7,'Categories can run concurrently. Case covers mechanical sources and Blender. PCB includes board generators and KiCad exports. RF includes antenna analyses. Other calculations covers notebook and costing code. Integration includes drawings, architecture, verification and shared notes.')
message(w,21,7,'The Scenario tab contains an illustrative what-if calculation. It is independent of the timing evidence. The original project spans six time windows. The present analysis is excluded.')
w.freeze_panes(5,1)
w=sheet('Scenario',[34,22,23,23,24],'Illustrative API replay    /    Edit the blue cells')
message(w,1,5,'No actual usage ledger was available. These assumptions show how context reuse changes costs. GPT-6 Astra is a comparison rate. The exact model variant used by the session is unknown.')
heading(w,3,['Variable','Assumption','Interpretation','',''])
for i,(name,v,form,s) in enumerate([('New input per million',10,'$0.00','USD, standard short-context input'),('Cached input per million',1,'$0.00','USD per million cache reads'),('Output per million',50,'$0.00','USD per million output tokens'),('Requests',200,'#,##0','Illustration only. Tool executions do not count model requests.'),('Mean input per request',50000,'#,##0','Includes repeated context, system text and tool results.'),('Cached share of inputs',.95,'0.0%','Assumed cache reuse across requests.'),('Output multiplier',2,'0.0"x"','Assumed total output relative to saved text, including intermediate work.')],4):
 w.write(i,0,name,plain);w.write(i,1,v,fmt(num_format=form,bg_color='#E7F3FF',font_color='#0055A5',bold=True));w.merge_range(i,2,i,4,s,note);w.set_row(i,25)
w.data_validation('B10',{'validate':'decimal','criteria':'between','minimum':0,'maximum':1})
heading(w,12,['Scenario','New input','Cached input','Output','API price, USD'])
for i,h in enumerate([.95,.8,0],13):
 r=i+1;w.write(i,0,['Selected assumptions','80% cached input','No cached input'][i-13])
 share=['B10','0.8','0'][i-13]
 w.write_formula(i,1,f'=B8*B9-C{r}',integer,1e7*(1-h))
 w.write_formula(i,2,f'=B8*B9*{share}',integer,1e7*h)
 w.write_formula(i,3,'=Project!F10*B11',integer,tokens*2)
 w.write_formula(i,4,f'=(B{r}*B5+C{r}*B6+D{r}*B7)/1000000',money,100*(1-h)+10*h+tokens*.0001)
message(w,17,5,'For comparison, GPT-6 Sol standard short-context prices were $2 new input, $0.20 cached input and $10 output per million tokens. Excludes explicit cache-write fees, long-context premiums, hosting and separate tool charges.')
w.write_url('A20','https://developers.openai.com/api/docs/pricing/',string='OpenAI developer pricing')
for name,sizes,label in [('windows',[28,28,15,53,55],'Activity windows    /    UTC'),('timers',[14,18,48,28,28,17],'Timed tools    /    Endpoints estimated from file timestamps'),('source',[14,22,52,22],'Changed text    /    o200k_base tokens per archived file')]:
 data=read(name);w=sheet(name.capitalize(),sizes,label);heading(w,2,data[0]);w.freeze_panes(3,1)
 for i,rr in enumerate(data[1:],3):
    for j,t in enumerate(rr):
        if name=='windows' and j==2 or name!='windows' and j==len(rr)-1:w.write(i,j,float(t),integer if name=='source' else fnum)
        else:w.write(i,j,t,plain)
 w.autofilter(2,0,len(data)+1,len(sizes)-1)
book.close()
