"""Ordered policy. No endpoints or user profile values."""
from collections import OrderedDict

# Full names use =. All other entries are DNS-label suffixes.
# Marked @!cn records are omitted from domestic service files.
# Only named DLC files are selected, never their implicit children.
plan = OrderedDict()
def group(name, policy, files='', extra=''):
    plan[name]=(policy,files.split(),extra.split())

group('Local','DIRECT',extra='localhost local home.arpa')
group('WeChat','DIRECT',extra='wechat.com weixin.com weixin.qq.com wx.qq.com wechatpay.com tenpay.com servicewechat.com wechatos.net weixinbridge.com wx.gtimg.com qpic.cn qlogo.cn =apd-pcdnwxlogin.teg.tencent-cloud.net =wup.imtt.qq.com')
group('ChinaAI','DIRECT','deepseek doubao','deepseek.com doubao.com kimi.com moonshot.cn qwen.ai qwen.com bigmodel.cn zhipuai.cn yuanbao.tencent.com')
group('ChinaMedia','DIRECT','douyin kuaishou bilibili bilibili-cdn xiaohongshu sina netease youku iqiyi douban zhihu','weibo.com rednote.com xhscdn.com music.163.com iqiyipic.com bdimg.com pstatp.com snssdk.com')
group('ChinaApps','DIRECT','tencent baidu alibaba jd pinduoduo meituan didi feishu dingtalk xiaomi huawei unionpay amap cainiao eleme','qq.com alipay.com alipayobjects.com taobao.com tmall.com jd.com 360buyimg.com yangkeduo.com pinduoduo.com pddpic.com mi.com miui.com baidubce.com amap.com aliyuncs.com myqcloud.com 12306.cn')
group('AppleLocal','DIRECT',extra='push.apple.com push-apple.com.akadns.net guzzoni.apple.com siri.apple.com smoot.apple.com =dejavu.apple.com =sequoia.apple.com =iosapps.itunes.apple.com =apps.apple.com =itunes.apple.com mzstatic.com')
group('TestFlight','Beta',extra='testflight.apple.com =beta.apple.com')
group('AppleAI','Intelligence','apple-intelligence icloudprivaterelay','=api-siri-prod.apple.com ropes.apple.com issuer.apple.com apple-relay.apple.com =apple-carry-relay.cloudflare.com')
group('AppleTV','AppleVideo','apple-tvplus')
group('AppleNews','News',extra='=news-client-search.apple.com news.apple.com')
group('Apple','AppleServices','apple apple-dev apple-update apple-pki apple-music apple-podcasts icloud itunes','apple.com icloud.com cdn-apple.com')
for key in ['OpenAI','Claude','Gemini','Copilot','OtherAI']:
    group(key,key,'github-copilot' if key=='Copilot' else '')

# Reviewed subset of v2fly/domain-list-community data/meta-ai at the release pin
# 3a53715eba601416e75ec5b656bf8ca2f7d08dcb. See upstream PR #4348.
# Keep the AI subset ahead of social and global rules. Shared login and CDN
# hosts stay on their existing policies. Changes require full delta review.
META_AI = ('ai.meta.com aidemos.meta.com llama.com meta.ai metaaiusercontent.com '
           'metaaivm.com muse.ai vibes.ai').split()
plan['OtherAI'][2].extend(META_AI)
group('Telegram','Chat','telegram')
group('YouTube','Video','youtube','youtu.be googlevideo.com ytimg.com youtube-nocookie.com')
group('GoogleCN','DIRECT',extra='google.cn g.cn gstatic.cn =fonts.googleapis.com =fonts.gstatic.com =dl.google.com =dl.l.google.com')
group('Google','Search','google android google-play google-scholar googlefcm','google.com googleapis.com gstatic.com googleusercontent.com')
group('TikTok','ShortVideo','tiktok','tiktok.com tiktokv.com tiktokcdn.com')
group('Netflix','Cinema','netflix')
group('Disney','DisneyVideo','disney')
group('Spotify','Music','spotify')
group('X','Social','twitter','x.com t.co')
group('Meta','SocialOther','facebook instagram threads whatsapp')
group('Discord','Community','discord')
group('Reddit','Community','reddit')
group('GitHub','Code','github','github.com githubusercontent.com githubassets.com ghcr.io')
# DLC github and Synlence GitHub now use numeric regexes. Preserve only
# the 20 previously published exact hosts, never the shared storage suffix.
GITHUB_RESULTS = {f'productionresultssa{i}.blob.core.windows.net' for i in range(20)}
plan['GitHub'][2].extend('='+h for h in sorted(GITHUB_RESULTS))
group('Docker','Containers','docker','docker.com docker.io')
group('OneDrive','Drive','onedrive')
group('MicrosoftLocal','DIRECT',extra='microsoft.com windowsupdate.com windowsupdate.microsoft.com')
group('Microsoft','Office','microsoft microsoft-pki bing msn')
group('Steam','Games','steam')
group('PayPal','Payment','paypal')
group('Wise','Transfer','wise')
group('China','DIRECT')
group('Global','Proxy')
group('TelegramIP','Chat')

# Specific storage hosts must precede their cloud providers.
for specific,broad in [('Discord','Google'),('Steam','Microsoft')]:
    keys=list(plan)
    keys.remove(specific)
    keys.insert(keys.index(broad),specific)
    plan=OrderedDict((k,plan[k]) for k in keys)
plan['Gemini'][2].append('=lens.google.com')
plan['AppleAI'][2].append('=gspe1-ssl.ls.apple.com')
plan['ChinaMedia'][2].append('music.126.net')
plan['AppleLocal'][2].extend(['=buy.itunes.apple.com','=init.itunes.apple.com','appldnld.apple.com','swcdn.apple.com','swdownload.apple.com','updates.cdn-apple.com','oscdn.apple.com'])
plan['ChinaApps'][1].extend(['aliyun','aliyun-drive','qcloud','tencent-tme'])
plan['TikTok'][2].extend('byteoversea.com byteintlapi.com ibytedtos.com ibyteimg.com ipstatp.com isnssdk.com sgpstatp.com'.split())

# Keep infrastructure, payment, login and analytics hosts out of AI.
filters = {
 'OpenAI':('openai','chatgpt openai oaiusercontent oaistatic oaistatsig sora.com searchgpt.com'),
 'Claude':('anthropic','anthropic claude clau.de'),
 'Gemini':('google-ai',''),
 'Copilot':('copilot','copilot sydney.bing.com'),
 'OtherAI':('global','cursor.com cursor.sh cursorapi.com cursor-cdn.com cursorvm.com windsurf.com perplexity.ai perplexity.com pplx.ai openrouter.ai x.ai grok.com grok.x.com grokusercontent.com mistral.ai midjourney.com poe.com groq.com huggingface.co meta.ai elevenlabs.io cohere.com character.ai runwayml.com replicate.com')
}
for n,p,f,e in [('Speedtest','Speed','ookla-speedtest',''),('Tesla','DIRECT','tesla',''),('Riot','RiotGames','riot',''),('Emby','MediaServer','','emby.media emby.tv'),('PikPak','CloudDrive','pikpak','mypikpak.com'),('Overseas','International','','hoyoverse.com hoyo.link genshinimpact.com honkaistarrail.com bilibili.tv biliintl.com')]:
    group(n,p,f,e)
for n in ['China','Global','TelegramIP']:
    plan.move_to_end(n)

# New providers reuse existing policy names. Leave legacy providers usable.
plan['ChinaApps'][2].extend('shanghaidisneyresort.com leagueoflegends.cn lpl.com.cn'.split())
plan['GoogleCN'][2].append('=services.googleapis.cn')
for priority, before, parent, patterns in [
    ('GooglePriority', 'GoogleCN', 'Google', '=scholar.google.cn'),
    ('MicrosoftPriority', 'MicrosoftLocal', 'Microsoft', 'teams.microsoft.com =graph.microsoft.com cloud.microsoft'),
]:
    group(priority, plan[parent][0], extra=patterns)
    order = list(plan)[:-1]
    order.insert(order.index(before), priority)
    plan = OrderedDict((key, plan[key]) for key in order)

# Keep the published first matches until each new upstream change is reviewed.
# Exceptions are group-specific and retain the original match type.
DEFERRED_ADDITIONS = {
    # Keep the pre-existing China and ChinaMedia matches for this source update.
    'ChinaAI': {('DOMAIN-SUFFIX', 'runninghub.cn'), ('DOMAIN-SUFFIX', 'updream.cn'),
                ('DOMAIN', 'updream.bilibili.com'), ('DOMAIN', 'rh-images.xiaoyaoyou.com'),
                ('DOMAIN', 'rh-canvas-files.xiaoyaoyou.com'), ('DOMAIN', 'rh-canvas-static.xiaoyaoyou.com')},
    'ChinaApps': {('DOMAIN-SUFFIX', h) for h in ('aipage.cn','tencentmaas.com','bcehost.com')},
    'Gemini': {('DOMAIN-SUFFIX', 'google.ai'), ('DOMAIN', 'lh3.googleusercontent.com'),
               ('DOMAIN', 'jetski-webchannel.googleapis.com'),
               ('DOMAIN', 'antigravity-cli-auto-updater-974169037036.us-central1.run.app')},
    'China': {('DOMAIN-SUFFIX', 'lovart.ai')},
}
RETAINED_RULES = {'Global': {('DOMAIN-SUFFIX', 'lovart.ai')},
                  'China': {('DOMAIN-SUFFIX', 'wang')}}

# Hold reviewed candidates outside the published set pending a separate decision.
STAGED_SUFFIXES = {
    "China": [
        "allsaints.group",
        "allsaints.site",
        "allsaints.tv",
        "allsaintsm.com",
        "asofme.com",
        "asofone.com",
        "asofone.xyz",
        "baiduyijian.com",
        "cddyjy.com",
        "cgsan.com",
        "cysuo.com",
        "doubao.link",
        "kdgalaxy.com",
        "qianwenaiapi.com",
        "tencentcloudmaas.com"
    ],
    "ChinaAI": [
        "doubao.link"
    ],
    "ChinaApps": [
        "baiduyijian.com",
        "cysuo.com",
        "tencentcloudmaas.com"
    ],
    "Global": [
        "int-azure-api.net",
        "nano.org",
        "regprivate.ru",
        "utopia.cool",
        "v2ex.pro",
        "vneshtbank.ru",
        "windows-ppe.net"
    ],
    "Microsoft": [
        "windows-ppe.net"
    ]
}
for category, suffixes in STAGED_SUFFIXES.items():
    DEFERRED_ADDITIONS.setdefault(category, set()).update(('DOMAIN-SUFFIX', item) for item in suffixes)
