"""Reproducible week-6 SCTS evaluation. No ML prediction is claimed."""
from __future__ import annotations
import argparse,csv,json,math
from pathlib import Path

SEVERITY={'critical':1.,'high':.8,'medium':.5,'low':.2,'info':.1}
KNOWN={'critical_interface_reachable','verified_not_reachable'}

def score(findings,stage5,behavior_weight=.4,impact_weight=.6):
    if not (math.isfinite(behavior_weight) and math.isfinite(impact_weight) and 0<=behavior_weight<=1 and 0<=impact_weight<=1 and math.isclose(behavior_weight+impact_weight,1.,abs_tol=1e-9)):
        raise ValueError('Weights must be finite, nonnegative, and sum to 1')
    b=1-max((SEVERITY.get(f.get('severity','info'),.1)*float(f.get('confidence',1)) for f in findings),default=0)
    impacts=[x for rows in stage5.get('packages',{}).values() for x in rows]
    if not impacts:
        return {'behavior_trust':b,'impact_trust':None,'final_scts':b,'analysis_status':'partial','coverage':'no_findings'}
    if any(x.get('impact_status') not in KNOWN or x.get('impact_score') is None for x in impacts):
        return {'behavior_trust':b,'impact_trust':None,'final_scts':b,'analysis_status':'partial','coverage':'unknown_impact'}
    i=1-max(float(x['impact_score']) for x in impacts)
    return {'behavior_trust':round(b,6),'impact_trust':round(i,6),'final_scts':round(behavior_weight*b+impact_weight*i,6),'analysis_status':'complete','coverage':'known'}

def get_findings(stage5, input_path):
    if input_path.exists():
        data=json.loads(input_path.read_text()); return data.get('findings',[])
    # Stage 5 retains severity/confidence; use only fields available in this handoff.
    return [{'finding_id':x.get('finding_id'),'severity':x.get('severity'),'confidence':x.get('finding_confidence')} for rows in stage5.get('packages',{}).values() for x in rows]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--handoff',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    records=[]
    for stage_path in sorted((args.handoff/'02_full_results').glob('E*/run_*/stage5.json')):
        scenario=stage_path.parts[-3];run=stage_path.parts[-2];data=json.loads(stage_path.read_text());f=get_findings(data,stage_path.parent/'inputs/stage4_findings_region_enriched.json')
        res=score(f,data)
        records.append({'scenario':scenario,'run':run,'finding_count':len(f),**res})
    with (args.output/'baseline_scores.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    # Runtime observed labels are scenario-level evidence, NOT independent predictions.
    runtime={'E1':('REFERENCE',0.,14.303),'E2':('UNCHANGED',0.,14.168),'E3':('CHANGED',-.70,5.448),'E4':('RESTORED',0.,13.797),'E5':('UNCHANGED',0.,13.757)}
    with (args.output/'two_axis_results.csv').open('w',newline='') as f:
        cols=list(records[0])+['runtime_effect_observed','speed_p95_change_fraction','odom_path_mean_m','runtime_impact_score']
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
        for r in records:
            label,change,odom=runtime[r['scenario']];w.writerow({**r,'runtime_effect_observed':label,'speed_p95_change_fraction':change,'odom_path_mean_m':odom,'runtime_impact_score':''})
    # sensitivity: no performance optimization or independently validated threshold
    with (args.output/'weight_sensitivity.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['scenario','run','behavior_weight','impact_weight','final_scts']);w.writeheader()
        for r in records:
            if r['impact_trust'] is None:continue
            for n in range(11):
                wb=n/10;w.writerow({'scenario':r['scenario'],'run':r['run'],'behavior_weight':wb,'impact_weight':1-wb,'final_scts':round(wb*r['behavior_trust']+(1-wb)*r['impact_trust'],6)})
    print(json.dumps({'runs':len(records),'complete':sum(x['analysis_status']=='complete' for x in records),'output':str(args.output)},ensure_ascii=False))
if __name__=='__main__':main()
