import json,glob,sys
for lb in sys.argv[1:]:
    for f in sorted(glob.glob((__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v6_1/results/chk/%s_*/check_map.json')%lb)):
        d=json.load(open(f)); lr=d.get('limb_roll',{})
        fails=[(r['control'],r['axis'],r['rot_err_deg'],r['press_read_loss_mm']) for r in lr.get('fail',[])]
        print(f.replace(chr(92),'/').split('/')[-2][len(lb)+1:].ljust(22),'limb_roll',lr.get('verdict'),'fails',len(fails),fails[:4],'| problems',len(d['problems']),'restored',d.get('restored'),'| notes',[n[:60] for n in d['notes'] if 'failed' in n])
