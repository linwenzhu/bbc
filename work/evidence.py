from arch import *
cases=[
('BBchannelUI','BBchannelWindow.startBB','mainloop'),
('BBchannelUI','OperateSettingBtn.saveOperateOrder','strategyTmp SS round _turn turn _strategy _extraStrategy'),
('FGObattle','Battle.fight','SS get round _turn turn _strategy pickCardsByStrategy'),
('advancedSetting','LoadStrategy.load.window.<lambda>.<listcomp>','set get'),
('imageRecognition','Template.findBest','match minMaxLoc threshold'),
('consts','<module>','getcwd WorkingDir'),
('BBchannelUI','<module>','__name__ __main__ BBchannelWindow bbchannel startBB'),
('BBchannelUI','Start.startScript.run','Battle start run battle startBattle'),
('BBchannelUI','PageFrame.__init__','FGOdevice device'),
('BBchannelUI','BBchannelWindow.saveJsons','scripts_settings.json UIsettings.json dump'),
('BBchannelUI','Menu.openSettingFile','askopenfilename load'),
('consts','Consts','WorkingDir strategy StrategyPath UIsettings.json scripts_settings.json load'),
('advancedSetting','LoadStrategy.load','StrategyPath askopenfilename open load .json'),
('advancedSetting','LoadStrategy.load.load','tag strategy strategys'),
('advancedSetting','LoadStrategy.load.<lambda>','set check_vars'),
('advancedSetting','ExportStrategy.export.export','StrategyPath asksaveasfilename dump tag strategy'),
('advancedSetting','AdvancedST.load_old','oldstrategys.json load'),
('advancedSetting','AdvancedST.saveStrategy.save','strategy strategyTmp extraStrategyTmp'),
('FGObattle','Battle.argsInit','strategyTmp extraStrategyTmp strategy strategys status_info.json'),
('FGObattle','Battle.pickCardsByStrategy','card1 card2 card3 breakpoint colorFirst pickCardsByStrategy_'),
('FGObattle','Battle.pickCardsByStrategy_','card1 card2 card3 breakpoint colorFirst'),
('device','FGOdevice.snapshot','snapshotDevice snapshot exist touch'),
('device','FGOdevice.updateScreen','snapshot screen'),
('device','FGOdevice.touch','operateDevice touch'),
('imageRecognition','exist','updateScreen match'),
('imageRecognition','Template.match','matchTemplate'),
('mumudevice','Mumudevice.capture','nemu_capture_display'),
('mumudevice','Mumudevice.snapshot','capture'),
('mumuApi','Mumuapi.__init__','WinDLL CDLL windll nemu_capture_display'),
]
for name,key,terms in cases:
    for k,f in objects(get(name)):
        if k==key:
            ins=instructions(f)
            print(name,k,' '.join(str(i.offset)+':'+i.opname+'='+str(i.argval) for i in ins if str(i.argval) in terms.split()))
            if name=='FGObattle' or 'startScript' in key or 'LoadStrategy.load.load'==key:
                print(' '.join(str(i.argval) for i in ins if i.opname.startswith('LOAD_') and ('trateg' in str(i.argval) or 'ard' in str(i.argval) or 'attle' in str(i.argval) or 'tag'==str(i.argval)))[:300])
            if name=='BBchannelUI' and k=='<module>':print(' '.join(str(i.argval) for i in ins[-18:]))
