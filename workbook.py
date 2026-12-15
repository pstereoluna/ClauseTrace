"""Rebuild results before writing the Excel workpaper."""
import io
import textwrap
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from audit import reconcile


def workbook(payload):
    docs, history = payload['docs'], payload['history']
    report = reconcile(docs)
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(title, headers, widths, records):
        ws = wb.create_sheet(title)
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = 'B2'
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_title_rows = '1:1'
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width
        for idx, values in enumerate([headers, *records], 1):
            lines = 1
            for j, v in enumerate(values, 1):
                val = ILLEGAL_CHARACTERS_RE.sub('', str(v if v is not None else ''))
                if len(val) > 32767:
                    raise ValueError('Split long evidence lines before exporting.')
                cell = ws.cell(idx, j, val)
                cell.data_type = 's'
                cell.alignment = Alignment(wrap_text=True, vertical='center')
                bg = ('153E40' if idx == 1 else {'Exception':'FDE2D5','Review':'FFF0C2',
                      'Match':'D8EFE8'}.get(val, 'F0F5F3' if idx%2 == 0 else 'FFFFFF'))
                cell.fill = PatternFill('solid', fgColor=bg)
                cell.font = Font(name='Calibri', size=11, bold=idx == 1 or j == 1,
                                 color='FFFFFF' if idx == 1 else '173F42')
                lines = max(lines, len(textwrap.wrap(val, max(6,widths[j-1]-4))))
            ws.row_dimensions[idx].height = min(400, 15*lines+16)
        ws.auto_filter.ref = ws.dimensions
        return ws

    findings = report['rows']
    latest = {r['id']:r for r in history if r['revision'] == payload['revision']}
    sheet('Summary',['ClauseTrace','Workpaper overview'],[28,92],[
        ['Scope','One USD contract. Compare all invoices to the full contract, including any partial billings.'],
        ['Files / records',len(docs)],['Checks',len(findings)],
        *[[s,sum(r['status']==s for r in findings)] for s in ('Match','Exception','Review')],
        ['Basis','Net days from invoice date, calendar days. Check timing assumptions and partial billings.'],
        ['Evidence','See Evidence for quoted lines and Sources for extracted text. Edited lines require confirmation.'],
        ['Review','Dispositions are session notes. They do not change rule outcomes. Verify against original documents.']])
    cols=['Documents','Check','Result','Expected','Observed','Note','Evidence','Disposition','Reviewer','Comment']
    for title in ('Exceptions','Checks'):
        data=[]
        for r in findings:
            if title=='Exceptions' and r['status']=='Match':
                continue
            note=latest.get(r['id'],{})
            data.append([r['scope'],r['title'],r['status'],r['expected'],r['actual'],r['detail'],
                         ', '.join(r['evidence']),note.get('decision','Open'),note.get('who',''),note.get('note','')])
        ws=sheet(title,cols,[19,26,16,29,29,38,28,20,20,40],data)
        for n,row in enumerate(data,2):
            if row[6]:
                from openpyxl.worksheet.hyperlink import Hyperlink
                ws.cell(n,7).hyperlink=Hyperlink(ref='G'+str(n),location="'Evidence'!A"+str(int(row[6].split(',')[0][1:])+1))
    sheet('Evidence',['ID','Doc','File','Field','Page / row','Line','Method','Edited page','Source text'],
          [12,10,34,22,16,10,16,16,85],
          [[e[k] for k in ('id','doc','name','field','page','line','method','edited','text')] for e in report['evidence']])
    sheet('Review log',['Time (UTC)','Revision','Check','Documents','Reviewer','Disposition','Reason','At review','Expected','Observed','Evidence at review'],
          [29,12,28,20,22,20,65,16,30,30,75],[[r.get(k,'') for k in ('time','revision','title','scope','who','decision','note','outcome','expected','actual','sources')] for r in history])
    sheet('Sources',['Doc','Role','File','Page / row','Method','Original extraction','Reviewed text'],
          [10,16,30,14,16,72,72],[[f'D{n:02}',d['role'],d['name'],p['page'],p['method'],p['original'],p['text']]
          for n,d in enumerate(docs,1) for p in d['pages']])
    buf=io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
