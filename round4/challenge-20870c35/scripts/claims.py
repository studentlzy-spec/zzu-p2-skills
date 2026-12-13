"""Screen for stronger wording than the evidence warrants. Flags require source review."""
import re
CUE={
'cause':r'\b(?:causes?|caused|causing|causal(?:ly)?|attributable to|leads? to|led to|proves?|guarantees?)\b|导致|造成|证明了?|必然使|直接引起|因果(?:效应|关系)',
'scope':r'\b(?:always|universally|every (?:case|file|site|patient|population)|all (?:cases|files|sites|patients|populations|conditions)|guaranteed)\b|普遍适用|所有(?:场景|样本|群体|情况|人群|患者|条件|文件)|一律|总是|必定',
'significance':r'\b(?:statistically significant|significantly (?:faster|higher|lower|better))\b|差异显著|显著(?:性|提高|降低|优于)|统计学意义'}
NEG=r"\b(?:not|no|cannot|can['’]t|never|doesn['’]t|insufficient|without|unclear|whether|cannot infer|cannot establish)\b|无法|不能|不可|并非|尚未|未能|不(?:代表|意味着|能|会|足以|具有|支持|可|一定|证明|存在)|不足以|缺乏|没有|尚无|难以|不具|未见|是否|[不无未非]$"
def cues(value):
    for sentence in re.split(r'[\n。！!；;]|(?<![0-9])\.(?:\s|$)',str(value or '')):
        for part in re.split(r'(?i)\b(?:but|yet|however)\b|但是|但|然而|[,，]',sentence):
            if '?' in part or '？' in part:continue
            for kind,pat in CUE.items():
                for match in re.finditer(pat,part,re.I):
                    prefix=part[max(0,match.start()-58):match.start()]
                    tail=part[match.end():].strip()
                    if re.search(NEG,prefix,re.I) or re.search(r'(?i)^(?:is |was |are )?(?:unproven|unsupported|not |uncertain|不成立|尚不明确|未证实|不能成立|证据不足)',tail):continue
                    yield kind,match.group()

def examine(page,actual,no):
    """Never infer the right to generalize from a citation ID or from the plan's own conclusion."""
    checks=[];issues=[]
    refs=page.get('materials',[])+page.get('anchors',[])
    permitted=page.get('support',{})
    grade=str(page.get('strength','')).strip()
    limited=bool(re.search(r'(?i)descriptive|association|observational|single (?:file|pair|case)|描述性|观察性|相关性|单例',grade))
    entries=[('title',actual.get('claim')),('takeaway',page.get('takeaway')),('notes',actual.get('notes'))]
    entries += [('shape '+str(v.get('id','?')),v.get('text')) for v in actual.get('objects',[])]
    entries += [('answer',q.get('answer')) for q in actual.get('questions',[])]
    for where,copy in entries:
        for kind,word in cues(copy):
            rule=permitted.get(kind,{})
            quote=str(rule.get('quote','')).strip()
            proof=next((r for r in refs if quote and str(r.get('quote','')).strip()==quote),None)
            ok=bool(proof and grade and rule.get('rationale') and rule.get('scope') and
                    any(k==kind for k,w in cues(quote)) and not (limited and kind in ('cause','scope')))
            checks.append(dict(field=where,wording=word,category=kind,source_quote=quote,
                disposition='inspect cited scope' if ok else 'revise or supply evidence'))
            if not ok:
                issues.append(f'Page {no} {where}: {kind} wording "{word}" exceeds documented support. Narrow the statement or bind direct evidence.')
    return dict(grade=grade,boundary=page.get('limit'),checks=checks,issues=list(dict.fromkeys(issues)))
