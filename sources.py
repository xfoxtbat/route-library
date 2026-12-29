from pathlib import Path

repos = {
    'syn': ('SynlenceLab/SynlenceRule','main'),
    'ai': ('VPSDance/ai-proxy-rules','main'),
    'base': ('Loyalsoldier/surge-rules','release'),
}
cn = 'WeChat BiliBili XiaoHongShu Sina DouYin KuaiShou Alibaba AliPay JingDong Pinduoduo MeiTuan DiDi Zhihu DouBan Baidu NetEase NetEaseMusic Youku TencentVideo Feishu DingTalk XiaoMi Huawei'.split()
world = 'AppleIntelligence TestFlight Apns AppStore AppleNews AppleTV Apple Telegram YouTube Googlecn Google TikTok Disney Netflix Twitter Facebook Instagram Threads Whatsapp Discord GitHub OneDrive Microsoft PayPal Wise Spotify Steam Reddit'.split()
providers = 'cn openai anthropic google-ai copilot global'.split()
paths = {('syn',n): f'Rules/Surge/{n}/{n}.list' for n in cn+world}
paths.update({('ai',n):f'rules/surge/{n}.list' for n in providers})
paths.update({('base',n):f'ruleset/{n}.txt' for n in ['direct','proxy','telegramcidr']})
repos['dlc'] = ('v2fly/domain-list-community','master')
