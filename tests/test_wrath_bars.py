"""Actual Create/Update/layout/style/pause/cancel DBT consumers, both engines."""
import argparse,os,sys,unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT
import wrath_peers_fixture as f
ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
def vm(kind):
    f.ROOT=ROOT;l=f.runtime(kind);f.dbt_consumer(l)
    l.execute('''a=DBT:CreateBar(60,'A','icon',false,true);b=DBT:CreateBar(40,'B','icon',false,true);barPrototype=getmetatable(a).__index;anchorWrites=0
function extend(w)
 local original=w.SetPoint;w.SetPoint=function(self,...)anchorWrites=anchorWrites+1;return original(self,...)end
 for _,key in ipairs({'SetFont','SetStatusBarTexture','SetTextColor','SetScale','SetTexCoord','Show','SetWidth'})do if not w[key]then w[key]=function(self,...)self[key..'Args']={...}end end end
end
for key,w in pairs(_G)do if type(key)=='string'and key:find('PeerDBTBar',1,true)and type(w)=='table'then extend(w)end end
for i=1,2 do local name='PeerDBTBar'..i;_G[name..'BarVariance']={Hide=function()end};_G[name..'BarVarianceBorder']={Hide=function()end}end
''')
    s=(ROOT/'DBM-StatusBarTimers/DBT.lua').read_text('utf-8-sig')
    for name in ['barPrototype:SetVariance','barPrototype:ApplyStyle']:
        a=s.index('function '+name+'(');b=s.find('\nfunction ',a+1)
        # ApplyStyle is followed by a do block: take its known final call.
        if name.endswith('ApplyStyle'):b=s.index('\nend',s.index('\tself:Update(0)',a))+4
        l.execute(s[a:b],name='@actual-'+name)
    return l
class Cases:
    def vm(self):return vm(self.kind)
    def test_stable_noanim_skips_only_anchor_writes(self):
        l=self.vm();l.execute("DBT:UpdateBars();anchorWrites=0;a:Update(.1);b:Update(.1);assert(anchorWrites==0 and a.timer==59.9 and b.timer==39.9 and PeerDBTBar1BarTimer.text=='59'and PeerDBTBar2BarTimer.text=='39');assert(PeerDBTBar1Bar.value>0 and PeerDBTBar2Bar.value>0)")
    def test_public_layout_call_still_forces_skin_writes(self):
        l=self.vm();l.execute("DBT:UpdateBars();PeerDBTBar1:SetPoint('BAD');anchorWrites=0;DBT:UpdateBars();assert(anchorWrites==2 and PeerDBTBar1.point[1]=='TOP')")
    def test_style_direct_option_offsets_and_reverse_reposition(self):
        l=self.vm();l.execute("a:ApplyStyle();b:ApplyStyle();anchorWrites=0;a:Update(.1);assert(anchorWrites==0);DBT.Options.Height=31;DBT.Options.BarXOffset=7;DBT.Options.ExpandUpwards=true;a:Update(.1);assert(PeerDBTBar2.point[4]==7 and PeerDBTBar2.point[5]==31);a:ApplyStyle();assert(PeerDBTBar1Bar.width==DBT.Options.Width and a.layoutFrame==a.frame)")
        l=self.vm();l.execute("DBT:UpdateBars();b:MoveToNextPosition();assert(b.layoutFrame==nil);anchorWrites=0;b:Update(.1);assert(anchorWrites==1 and PeerDBTBar2.point[5]==-(DBT.Options.Height+DBT.Options.BarYOffset))")
    def test_pause_resume_sort_and_cancel_keeps_remaining_bar_anchor(self):
        l=self.vm();l.execute("a:Pause();assert(a.paused and not b.paused);a:Update(5);assert(a.timer==60);a:Resume();a:Update(1);assert(a.timer==59);DBT.Options.Sort='Invert';DBT:UpdateBars(true);assert(PeerDBTBar2.point[5]==0);b:Cancel();assert(DBT.numBars==1 and not a.dead);a:Update(.1);assert(PeerDBTBar1.point[5]==0)")
    def test_animated_and_explicit_moving_bar_never_use_write_skip(self):
        l=self.vm();l.execute("DBT:UpdateBars();DBT.Options.BarStyle='DBM';anchorWrites=0;a:Update(.1);b:Update(.1);assert(anchorWrites==4);DBT.Options.BarStyle='NoAnim';a.moving='move';a.moveElapsed=1;a:Update(.1);assert(not a.moving)")
    def test_multiple_bar_reuse_frame_replacement_and_force_style(self):
        l=self.vm();l.execute("a:Cancel();local c=DBT:CreateBar(30,'C','icon',false,true);assert(DBT.numBars==2);c:ApplyStyle();assert(c.layoutFrame==c.frame);DBT:UpdateBars();local old=b.layoutFrame;b.frame=c.frame;b:Update(.1);assert(b.layoutFrame==c.frame);b.frame=old;b:ApplyStyle();assert(b.layoutFrame==old)")
    def test_noanim_operation_counts_are_bounded_by_changed_layout(self):
        l=self.vm();l.execute("for i=3,15 do DBT:CreateBar(60+i,'B'..i,'icon',false,true)end;DBT:UpdateBars();dbtPointWrites=0;for bar in DBT:GetBarIterator()do bar:Update(.01)end;assert(dbtPointWrites==0);DBT:UpdateBars();assert(dbtPointWrites==15 and DBT.numBars==15)")
    def test_missing_skip_mutation_is_detected(self):
        l=self.vm();l.execute("DBT:UpdateBars();anchorWrites=0;a:Update(.1);assert(anchorWrites==0)")
        s=(ROOT/'DBM-StatusBarTimers/DBT.lua').read_text('utf-8-sig')
        a=s.index('local function anchorBar(');b=s.index('\nfunction DBT:ApplyStyle()',a)
        source=s[a:b].replace('if skipUnchanged and not bar.moving','if false and not bar.moving')
        l.execute(source);l.execute('anchorWrites=0')
        with self.assertRaises(Exception):l.execute('a:Update(.1);assert(anchorWrites==0)')
class Lua51Bars(Cases,unittest.TestCase):kind=Lua51
class LuaJITBars(Cases,unittest.TestCase):kind=LuaJIT
if __name__=='__main__':
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--root',type=Path);a,left=p.parse_known_args()
    if a.root:ROOT=a.root.resolve()
    unittest.main(argv=[sys.argv[0]]+left)
