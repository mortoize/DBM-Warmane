"""Actual metadata -> timer constructor / loot row projections, both engines."""
import os,sys,unittest,argparse
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT
ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
HOST='''private={};DBM={Options={}};CL={UNKNOWN='Unknown'};calls=0;nativeCalls=0;itemCalls=0
function DBM:Debug()end
function GetAddOnMetadata(addon,key)legacyAddon={addon,key};return 'legacy-metadata'end
function GetCVar(name)legacyCVar=name;return '1'end;function GetCVarBool(name)legacyCVar=name;return true end
function GetSpellInfo(id)calls=calls+1;return 'Legacy'..tostring(id),'Rank 2','legacy-icon',37,false,1,id==53142 and 5000 or 1500,8,35 end
function GetItemInfo(link)itemCalls=itemCalls+1;lastLink=link;if uncached then return end;return 'Legacy item',link,4,80,70,'Armor','Cloth',1,'INVTYPE_CHEST','legacy-icon',100 end
function CSpell()C_Spell={GetSpellName=function(id)nativeCalls=nativeCalls+1;return 'Native'..id end,GetSpellTexture=function(id)nativeCalls=nativeCalls+1;return 'native-icon','other-icon'end}end
function CItem()C_Item={IsItemDataCachedByID=function(id)cacheId=id;return ready end,GetItemInfo=function(link)nativeCalls=nativeCalls+1;lastNativeLink=link;return 'Native item',link,3,80,70,'Armor','Cloth',1,'INVTYPE_CHEST','native-icon',100 end}end
'''
def block(s,start,end):a=s.index(start);return s[a:s.index(end,a)]
def vm(kind):
    l=kind(unpack_returned_tuples=True);l.execute(HOST)
    l.execute((ROOT/'DBM-Core/modules/Metadata.lua').read_text('utf-8-sig'),'DBM-Core',l.globals().private)
    s=(ROOT/'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')
    l.execute('local private=private;'+block(s,'function DBM:GetSpellInfo(spellId)','function DBM:UNIT_DIED(args)'))
    l.execute('M=private.Metadata')
    return l
class Cases:
    def vm(self):return vm(self.kind)
    def test_absence_legacy_full_tuples_and_original_input(self):
        l=self.vm();l.execute("assert(M:SpellName(5)=='Legacy5'and M:SpellIcon(5)=='legacy-icon');local n,r,i,c,f,p,cast,mi,ma=DBM:GetSpellInfo('A');assert(n=='LegacyA'and r=='Rank 2'and c==37 and p==1 and cast==1500 and mi==8 and ma==35);local a={DBM:GetSpellInfoNew('A')};assert(#a==7 and a[7]=='A'and a[4]==1500)")
    def test_native_first_cold_projections_do_not_replace_full_spell_contract(self):
        l=self.vm();l.execute("CSpell();assert(DBM:GetSpellName(123)=='Native123'and DBM:GetSpellIcon(123)=='native-icon'and calls==0 and nativeCalls==2);assert(select(4,DBM:GetSpellInfo(123))==37 and select(4,DBM:GetSpellInfoNew(123))==1500 and calls==2);assert(DBM:GetSpellName('Spell name')=='LegacySpell name'and nativeCalls==2)")
        s=(ROOT/'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')
        l.execute('local private=private;'+block(s,'local function GetAddOnMetadata(addon, key)','local SendAddonMessage =')+";function coldReads()return GetAddOnMetadata(2,'X-DBM-Mod'),GetCVar('Sound_EnableMusic'),GetCVarBool('Sound_EnableSFX')end")
        l.execute("C_AddOns={GetAddOnMetadata=function(a,k)assert(a==2 and k=='X-DBM-Mod');return 'native-metadata'end};C_CVar={GetCVar=function()return '0'end,GetCVarBool=function()return false end};local a,b,c=coldReads();assert(a=='native-metadata'and b=='0'and c==false and legacyAddon==nil and legacyCVar==nil);C_AddOns.GetAddOnMetadata=function()error('fault')end;C_CVar={GetCVar=function()return 0 end,GetCVarBool=function()return 0 end};a,b,c=coldReads();assert(a=='legacy-metadata'and b=='1'and c==true and legacyAddon[1]==2 and legacyCVar=='Sound_EnableSFX')")
    def test_partial_throw_false_nan_and_provider_change_fall_back(self):
        for value in ["false","nil","0/0","{}","''"]:
            l=self.vm();l.execute("C_Spell={GetSpellName=function()return "+value+" end,GetSpellTexture=function()return "+value+" end};assert(M:SpellName(123)=='Legacy123'and M:SpellIcon(123)=='legacy-icon')")
        for code in ["error('fault')","C_Spell={};return 'stale'","C_Spell.GetSpellName=false;return 'stale'"]:
            l=self.vm();l.execute("C_Spell={GetSpellName=function()"+code+" end};assert(M:SpellName(123)=='Legacy123');CSpell();assert(M:SpellName(123)=='Native123')")
    def test_native_info_table_shape_and_owned_scalar(self):
        l=self.vm();l.execute("row={name='N',iconID='native-path'};C_Spell={GetSpellInfo=function()return row end};local n=M:SpellName(123);row.name='Changed';assert(n=='N'and M:SpellIcon(123)=='native-path');row.iconID=777;assert(M:SpellIcon(123)=='legacy-icon')")
    def test_loot_cached_link_identity_and_no_uncached_native_request(self):
        l=self.vm();l.execute("CItem();link='|cffa335ee|Hitem:123:0:0:0:0:0:-4:10|h[Suffix]|h|r';ready=false;local n,r,i=M:LootItem(link);assert(n=='Legacy item'and itemCalls==1 and nativeCalls==0);ready=true;n,r,i=M:LootItem(link);assert(n=='Native item'and r==3 and i=='native-icon'and lastNativeLink==link and cacheId==123 and itemCalls==1)")
    def test_loot_false_error_or_cache_loss_falls_back_once(self):
        for fault in ["return false","error('bad')","ready=false;return 'Native',nil,3,nil,nil,nil,nil,nil,nil,'icon'"]:
            l=self.vm();l.execute("CItem();ready=true;C_Item.GetItemInfo=function()"+fault+" end;local n=M:LootItem('item:123');assert(n=='Legacy item'and itemCalls==1)")
        l=self.vm();l.execute("CItem();ready=false;uncached=true;local n,r,i=M:LootItem('item:123');assert(n==nil and r==nil and i==nil and itemCalls==1 and nativeCalls==0)")
    def test_real_timer_constructor_name_icon_and_hasted_implicit_cast(self):
        l=self.vm();s=(ROOT/'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')
        start=s.index('\tlocal function newTimer(self,');end=s.index('\n\tfunction bossModPrototype:NewCDCountTimer',start)
        l.execute('''local private=private;local tinsert=table.insert;local iconFolder='icon';local mt={__index={AddOption=function()end}};local timerTypeSimplification={};local waKeyOverrides={};bossModPrototype={};DBM_CORE_L={AUTO_TIMER_OPTIONS=setmetatable({},{__index=function()return '%s %s'end})};local L=DBM_CORE_L;'''+s[start:end]+'''
mod=setmetatable({timers={},localization={timers={},options={}}},{__index=bossModPrototype})''')
        l.execute("CSpell();local t=mod:NewCDTimer(20,123);assert(t.name=='Native123'and t.icon=='native-icon'and t.timer==20);local c=mod:NewCastTimer(12345);assert(c.timer==3 and c.type=='cast'and c.name=='Native12345'and c.icon=='native-icon');assert(calls==2)")
    def test_actual_loot_configure_row_and_uncached_fallback(self):
        l=self.vm();s=(ROOT/'DBM-Core/DBM-BossBannerToast.lua').read_text('utf-8-sig')
        start=s.index('local colorRarity =');end=s.index('\nlocal function BossBanner_AnimLootInsert',start)
        l.execute('''local private=private;local strfind=string.find;function IsDressableItem()return false end;function SetItemButtonQuality(_,q)quality=q end;ITEM_QUALITY_COLORS={[3]={r=0,g=0,b=1},[4]={r=1,g=0,b=1}};function w()return setmetatable({},{__index=function(t,k)return function(self,...)self[k..'Args']={...}end end})end;loot={ItemName=w(),Background=w(),Icon=w(),IconHitBox=w(),Count=w(),SetName=w(),PlayerName=w()};'''+s[start:end]+''';function configure(data)BossBanner_ConfigureLootFrame(loot,data)end''')
        l.execute("CItem();ready=true;data={itemLink='|cffa335ee|Hitem:123:0:0:0:0:0:0:0:0|h[Fallback]|h|r',quantity=2,texture='event-icon',lootSourceName='Boss'};configure(data);assert(loot.ItemName.SetTextArgs[1]=='Native item'and loot.Icon.SetTextureArgs[1]=='native-icon'and loot.Count.SetTextArgs[1]==2 and quality==3);ready=false;uncached=true;configure(data);assert(loot.ItemName.SetTextArgs[1]=='Fallback'and loot.Icon.SetTextureArgs[1]=='event-icon'and quality==4)")
class Lua51Metadata(Cases,unittest.TestCase):kind=Lua51
class LuaJITMetadata(Cases,unittest.TestCase):kind=LuaJIT
if __name__=='__main__':
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--root',type=Path);a,left=p.parse_known_args()
    if a.root:ROOT=a.root.resolve()
    unittest.main(argv=[sys.argv[0]]+left)
