"""Independent narrow arithmetic candidate, not a verified game rule.
Source: PathOfBuildingCommunity/PathOfBuilding-PoE2
commit cce19dded62c037ef570ebbcb7080dc18adb83cb
CalcOffence.lua lines 2848-2867, 3111-3126, 3217-3222, 3434-3447.
Models the ordinary weapon attack branch with positive rate and time factors.
The harmonic mean applies to the bothWeaponAttack combination branch.
"""
from decimal import Decimal as D, ROUND_HALF_UP

def speed(weapon_rate, *, gem_percent=0, final_percent=0, additional_time=0,
          base_speed_time=0, attack_time_factor=1, increased=0, more_factor=1,
          total_attack_time=0, total_cast_time=0):
    values=[D(str(x)) for x in (weapon_rate,gem_percent,final_percent,additional_time,base_speed_time,attack_time_factor,increased,more_factor,total_attack_time,total_cast_time)]
    if not all(x.is_finite() for x in values):
        raise ValueError("nonfinite input")
    w,g,f,a,b,t,i,m,ta,tc=values
    multiplier=1+(g+f)/100
    factor=((1+i/100)*m).quantize(D('.01'),rounding=ROUND_HALF_UP)
    if min(w,multiplier,factor,t)<=0:
        raise ValueError("unsupported nonpositive factor")
    base=(1/(w*multiplier)+a/multiplier+b)*t
    duration=base/factor+ta+tc
    if duration<=0:
        raise ValueError("nonpositive duration")
    return {'speed':1/duration,'status':'RULE_CANDIDATE','certified':False}

def alternating_rate(main,off):
    a,b=D(str(main)),D(str(off))
    if not a.is_finite() or not b.is_finite() or min(a,b)<0:
        raise ValueError("invalid rate")
    return D(0) if min(a,b)==0 else 2/(1/a+1/b)

if __name__=='__main__':
    assert abs(speed(2,increased=25)['speed']-D('2.5'))<D('1e-20')
    assert abs(speed(2,gem_percent=20,final_percent=10)['speed']-D('2.6'))<D('1e-20')
    timed_attack = speed(
        2, gem_percent=20, final_percent=5, additional_time='0.125',
        base_speed_time='0.1', attack_time_factor='0.8', increased=13,
        more_factor='1.11', total_attack_time='0.08', total_cast_time='0.02',
    )
    assert timed_attack == {'speed': 1 / D('0.484'), 'status': 'RULE_CANDIDATE', 'certified': False}
    assert abs(alternating_rate(1,2)-D(4)/3)<D('1e-20')
    assert alternating_rate(0,2)==0
    print('synthetic speed candidate checks passed')
