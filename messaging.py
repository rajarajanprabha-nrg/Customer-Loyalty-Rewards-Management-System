"""Optional LangChain/OpenAI content generation, with auditable offline template fallback."""
import os,json,re
from pathlib import Path
from generate_data import BASE
from loyalty import csvlog,connect,audit,export_audit,initialize,ASOF
from dotenv import load_dotenv
load_dotenv(BASE/'.env')
RULES={
'reward':'Return JSON with subject (max 60 chars), body (100-150 words), and CTA. Warm greeting, reward, why relevant, points cost and deadline.',
'milestone':'Return JSON subject, body (80-120 words), CTA. Congratulate on stated milestone and reference offered perk.',
'winback':'Return JSON subject, body (100-150 words), CTA. Reconnect respectfully; mention stated inactivity, specific reward and deadline.',
'feedback':'Return JSON subject, body (300-400 words), CTA. Summarize NPS, themes, segment caveats and recommendations.',
'monthly':'Return JSON subject, body (450-550 words), CTA. Discuss members, tiers, points, engagement, ROI, uplift, three risks and three recommendations. Cite only supplied numbers.',
'segment':'Return JSON subject, body, CTA. Describe the suggested business segment and action using supplied statistics.',
'scenario':'Return JSON subject, body, CTA. Compare simulated ROI and explain assumptions and risks.'}
def fallback(kind,c):
    name=c.get('name','Member');reward=c.get('reward','a category reward');cost=c.get('points_cost',0);tier=c.get('tier','member');segment=c.get('segment','loyalty');days=c.get('days',0);deadline=c.get('deadline','31 December 2026')
    if kind=='reward':return dict(subject=f'A reward chosen for {name}'[:60],body=f'Hello {name}, as a {tier} member in our {segment} group, you can explore {reward} for {cost} points. We selected this option using your recorded category preference, available balance and the eligible catalog. Your points are valuable, so please review the reward details before redeeming. If the reward suits your needs, visit the rewards catalog to claim it by {deadline}, subject to stock and program terms. You can also keep saving points for a different reward. We appreciate your participation and hope this makes your next shopping experience more rewarding.',cta='Explore eligible reward')
    if kind=='milestone':return dict(subject='Congratulations on your milestone!',body=f'Hello {name}, congratulations on your {c.get("milestone","membership anniversary")}! Thank you for being part of our loyalty community. Your {tier} membership gives you access to the program benefits shown in your profile. Explore {reward} for {cost} points if you would like to celebrate with a reward. Check the current catalog and available balance before redeeming. We hope your next visit is enjoyable and that you continue finding benefits that suit your preferences. There is no obligation to redeem, and your membership progress remains available in your account.',cta='View milestone benefits')
    if kind=='winback':return dict(subject='We would love to welcome you back',body=f'Hello {name}, it has been {days} days since your most recent recorded purchase. We understand that your needs may have changed. If you are interested in returning, you can explore {reward}, listed at {cost} points, through your existing {tier} membership. Review the current availability before deciding. This suggestion is based on your recorded preferences, not a commitment or automatic purchase. The offer is available until {deadline}, subject to terms and stock. You are welcome to ignore this message or update your communications preferences at any time. Thank you for having been part of our loyalty community.',cta='Review your reward options')
    facts='\n'.join(f'- {k}: {v}' for k,v in c.items())
    if kind=='feedback':body=f'Feedback summary (synthetic sample).\n\n{facts}\n\nThe supplied feedback reflects recurring themes around reward usefulness, category breadth, expiry and redemption thresholds. Review the relative frequency of each theme before prioritizing changes. NPS is a survey-based measure; it is not a causal indicator of retention. Investigate segment-level patterns only where sample sizes support comparison. Recommended actions: clarify expiry dates, simplify redemption instructions, and test expanded catalog choices with a randomized holdout.'
    elif kind=='monthly':body=f'Monthly loyalty overview (synthetic snapshot).\n\n{facts}\n\nThese metrics describe the generated dataset, not actual company performance. Monitor active membership, repeat behavior and redemption alongside the cost of outstanding points. Target offers only when predicted incremental benefit is positive. Three risks are model drift, point liability, and over-contacting members. Three recommendations are to run randomized offer experiments, monitor expiry fairness, and validate forecast calibration with actual cohorts.'
    else:body=f'{kind.title()} analysis (offline template).\n\n{facts}\n\nReview eligibility, validate assumptions and test changes before rollout.'
    return dict(subject=f'{kind.title()} summary',body=body,cta='Review recommendations')
def draft(kind,context,use_api=True):
    if kind not in RULES:raise ValueError('Unknown draft type')
    mode='offline template';err=''
    try:
        if not use_api or not os.getenv('OPENAI_API_KEY'):raise RuntimeError('API disabled or key missing')
        from langchain_openai import ChatOpenAI
        llm=ChatOpenAI(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),temperature=.3 if kind in ['feedback','monthly','segment'] else .4,max_retries=1,timeout=15)
        answer=llm.invoke([('system','Use only supplied synthetic facts. Never invent claims or personal attributes. No markdown fences. '+RULES[kind]),('human',json.dumps(context,default=str))]).content
        result=json.loads(re.sub(r'^\s*```(?:json)?|\s*```\s*$','',answer,flags=re.I))
        if not all(isinstance(result.get(k),str) for k in ['subject','body','cta']):raise ValueError('Invalid message JSON')
        result['subject']=result['subject'][:60];mode='OpenAI via LangChain'
    except Exception as exc:err=type(exc).__name__;result=fallback(kind,context)
    mid=str(context.get('member_id','period'));row=dict(at=ASOF.isoformat(),member_id=mid,kind=kind,mode=mode,error=err,subject=result['subject'],body=result['body'],cta=result['cta'])
    csvlog('genai_log.csv',list(row),row);initialize()
    with connect() as c:audit(c,int(mid) if mid.isdigit() else 0,'GenAI draft',f'{kind}: {mode}',ASOF)
    export_audit()
    folder={'reward':'reward_offers','milestone':'milestones','winback':'winback','feedback':'feedback_summaries','monthly':'monthly_narratives'}.get(kind,'drafts')
    path=BASE/'output'/folder;path.mkdir(exist_ok=True)
    (path/f'{mid}_{kind}.md').write_text(f'# {result["subject"]}\n\nMode: {mode}\n\n{result["body"]}\n\nCTA: {result["cta"]}',encoding='utf-8')
    return {**result,'mode':mode}
