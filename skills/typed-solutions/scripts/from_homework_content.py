"""
from_homework_content.py - draft a typed-solutions spec from an exam-revision-homework content.py

    python from_homework_content.py content.py WEEK > spec.py

Every ('w', ...) working block becomes one grid region, in order, and each T(text, ticks)
solution line becomes one typed line with `ticks` x \\tick. Text outside $...$ is wrapped in
\\text{} so it stays upright; LaTeX inside is kept. ALWAYS read and edit the draft: match the
taught methods and layout (typed-solutions Steps 1-2), drop prose ("Check:", long sentences),
and give each step its own line with continuation lines starting '='.
"""
import re, sys
def conv_math(m):
    m=re.sub(r'\\(?:left|right|big|Big|bigg)\s*([()\[\]|.])',lambda k:'' if k.group(1)=='.' else k.group(1),m)
    m=re.sub(r'\\(?:mathit)\{([^{}]*)\}',r'\1',m)
    m=re.sub(r"\^\{\\prime\}|\^\\prime","'",m)
    m=m.replace(r'\dfrac',r'\frac').replace(r'\tfrac',r'\frac').replace(r'\cdot',r'\times').replace(r'\ ',' ')
    m=m.replace(r'\circ',r'\deg').replace('^{\\deg}',r'\deg').replace(r'\leq',r'\le').replace(r'\geq',r'\ge')
    m=m.replace('~',' ').replace(r'\!','').replace(r'\;',' ').replace(r'\:',' ')
    m=re.sub(r'\\(?:displaystyle|quad\s*)',lambda k:r'\quad ' if 'quad' in k.group(0) else '',m)
    return m
def conv(s):
    s=s.replace(r'\$','$DOLLAR$')
    out=[]
    for i,part in enumerate(re.split(r'(?<!\\)\$',s)):
        if part=='DOLLAR': out.append('$'); continue
        if i%2: out.append(conv_math(part))
        else:
            t=part.replace('✓','')
            if t.strip(): out.append(r'\text{%s}'%t)
    t=' '.join(''.join(out).split())
    return t
def main(path, week):
    ns={}; exec(open(path,encoding='utf-8').read(), ns)
    wk=ns['WEEKS'][int(week)]
    print('# Draft typed-solutions spec from %s, week %s - edit before building.'%(path,week))
    print('SOL = {')
    k=0
    for b in wk['blocks']:
        if b[0]!='w': continue
        d=b[1]
        cols=[[conv(txt)+(' \\tick'*n) for txt,n in col] for col in d['sol']]
        print(' %d: [  # marks=%s'%(k,d.get('marks')))
        for col in cols:
            print('   [' + ',\n    '.join('r"%s"'%l.replace('"','\\"') for l in col) + '],')
        print(' ],')
        k+=1
    print('}')
if __name__=='__main__': main(sys.argv[1], sys.argv[2])
