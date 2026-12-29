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
