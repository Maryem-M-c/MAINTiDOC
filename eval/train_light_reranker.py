"""Apprentissage d'un reranker léger sur paires question/passage.
Ce n'est PAS un fine-tuning des poids BGE. Le modèle n'est pas activé automatiquement.
Négatifs faibles: passages d'autres pages; inspection humaine recommandée.
"""
import json
import re
from pathlib import Path
import random
import math
from collections import Counter
from sklearn.linear_model import LogisticRegression

def words(text):
    return re.findall(r"\w+",text.lower())

def features(q, text):
    a,b=Counter(words(q)),Counter(words(text))
    overlap=sum(min(a[k],b[k]) for k in a)
    cosine=sum(a[k]*b[k] for k in a)/(math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values())) or 1)
    return [overlap/(sum(a.values()) or 1),cosine,len(set(a)&set(b))/(len(set(a)|set(b)) or 1)]

def main():
    rng=random.Random(42)
    all_chunks=json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))
    chunks=[c for c in all_chunks if c.get("primary",True)]
    by_id={c["chunk_id"]:c for c in chunks}
    cases=[c for c in json.loads(Path("eval/candidates.json").read_text(encoding="utf-8"))
           if c.get("verifie") is True and c["chunk_id"] in by_id]
    def group(c):return (c["document_id"],c["page"])
    groups=sorted({group(c) for c in cases})
    rng.shuffle(groups)
    if len(groups)<5:
        raise SystemExit("Trop peu de pages annotées pour un test indépendant.")
    test_groups=set(groups[:max(1,len(groups)//4)])
    # Les passages des pages de test ne sont jamais vus en entraînement.
    train_pool=[c for c in chunks if group(c) not in test_groups]
    test_pool=[c for c in chunks if group(c) in test_groups]
    def examples(case,pool):
        pos=by_id[case["chunk_id"]]
        neg=[c for c in pool if group(c)!=group(case) and c["text"]!=pos["text"]]
        return [pos]+rng.sample(neg,min(9,len(neg)))
    X,y=[],[]
    for case in cases:
        if group(case) in test_groups:continue
        for i,c in enumerate(examples(case,train_pool)):
            X.append(features(case["question"],c["text"]));y.append(int(i==0))
    model=LogisticRegression(class_weight="balanced",random_state=42).fit(X,y)
    base,after=[],[]
    for case in cases:
        if group(case) not in test_groups:continue
        pairs=examples(case,test_pool)
        if len(pairs)<2:continue
        rng.shuffle(pairs)
        x=[features(case["question"],c["text"]) for c in pairs]
        for arr,scores in [(base,[v[1] for v in x]),(after,model.predict_proba(x)[:,1])]:
            ordered=sorted(range(len(x)),key=lambda i:scores[i],reverse=True)
            rank=next(j for j,i in enumerate(ordered,1) if pairs[i]["chunk_id"]==case["chunk_id"])
            arr.append(1/rank)
    if not base:raise SystemExit("Pas de test exploitable.")
    output={"type":"logistic_lexical_reranker","train_pairs":len(X),"test_queries":len(base),
            "baseline_mrr_at_sampled_candidates":sum(base)/len(base),
            "learned_mrr_at_sampled_candidates":sum(after)/len(after),
            "weights":model.coef_[0].tolist(),"intercept":float(model.intercept_[0]),
            "warning":"Candidats échantillonnés, négatifs faibles; non comparable au test BGE+Qdrant."}
    Path("eval/results_light_reranker.json").write_text(json.dumps(output,indent=2),encoding="utf-8")
    print(json.dumps(output,indent=2))
if __name__=="__main__":main()
