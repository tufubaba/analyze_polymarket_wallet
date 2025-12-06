import requests
import pandas as pd
import time
import random

# ================= 配置区 =================
# 这里填入你手动筛选出来的地址（填 Metamask 那个地址就行，脚本会自动找 Proxy）
TARGET_WALLETS = [
    "0xecd55daa7c6900683b804d1d4db935fbfabe43f4",
    "0xe9c6312464b52aa3eff13d822b003282075995c9",
    "0x6bab41a0dc40d6dd4c1a915b8c01969479fd1292",
    "0xc8ab97a9089a9ff7e6ef0688e6e591a066946418",
    "0x55be7aa03ecfbe37aa5460db791205f7ac9ddca3"
]

# 代理端口 (Clash 通常是 7890, V2Ray 是 1087)
PROXY_PORT = 7897 
PROXIES = {
    "http": f"http://127.0.0.1:{PROXY_PORT}",
    "https": f"http://127.0.0.1:{PROXY_PORT}"
}

# 伪装成浏览器 (防 401/403)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Origin": "https://polymarket.com",
    "Referer": "https://polymarket.com/"
}
# ===========================================

def get_proxy_wallet(eoa_address):
    """
    输入 MetaMask 地址，查询对应的 Polymarket 交易(Proxy)地址
    """
    url = "https://data-api.polymarket.com/users"
    params = {"address": eoa_address} # 这里的参数 key 是 address
    
    try:
        response = requests.get(url, params=params, headers=HEADERS, proxies=PROXIES, timeout=10)
        if response.status_code == 200:
            data = response.json()
            # 不同的 API 返回格式可能不同，通常是一个列表或对象
            # 假设返回列表
            if isinstance(data, list) and len(data) > 0:
                return data[0].get('proxyWallet')
            # 假设返回对象
            elif isinstance(data, dict):
                return data.get('proxyWallet')
    except Exception as e:
        print(f"⚠️ 查询 Proxy 地址失败: {e}")
    
    return None

def fetch_trades(proxy_address):
    """
    查询 Proxy 地址的交易记录
    """
    url = "https://data-api.polymarket.com/activity"
    params = {
        "user": proxy_address, # 这里必须用 Proxy 地址
        "limit": 500,
        "offset": 0
    }
    
    try:
        response = requests.get(url, params=params, headers=HEADERS, proxies=PROXIES, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"❌ 获取交易失败: {e}")
        return []

def analyze_wallet(eoa_address):
    print(f"\n🔍 开始侦查: {eoa_address}")
    
    # 1. 转换地址
    proxy_address = get_proxy_wallet(eoa_address)
    if proxy_address:
        print(f"✅ 找到真实交易地址 (Proxy): {proxy_address}")
    else:
        print(f"⚠️ 未找到 Proxy 地址，尝试直接使用原地址查询...")
        proxy_address = eoa_address

    # 2. 抓取数据
    activities = fetch_trades(proxy_address)
    
    if not activities:
        print("💨 该地址没有任何活动记录。")
        return

    # 3. 过滤出真正的成交 (Trade)
    trades = []
    for item in activities:
        # --- 修改开始 ---
        # 获取类型并转为大写，防止大小写不一致的问题
        act_type = str(item.get('type')).upper()
        
        # 只要是 TRADE 或者 ORDER (有些是 LIMIT_ORDER_CREATE) 都拿下来
        if 'TRADE' in act_type:  
            trades.append({
                "Time": item.get('timestamp'),
                "Type": item.get('type'), # 保持原始格式方便查看
                "Side": item.get('side'), # BUY / SELL
                "Asset": item.get('asset'),
                "Price": item.get('price'),
                "Size": item.get('size'),
                "Raw": str(item)
            })
    
    if not trades:
        print(f"⚠️ 找到了 {len(activities)} 条活动，但没有 'Trade' (成交)。可能是挂单未成交或纯转账。")
        # 打印一条活动看看是什么
        if len(activities) > 0:
             print(f"样本数据: {activities[0]['type']}")
        return

    # 4. 保存
    df = pd.DataFrame(trades)
    # 时间转换
    try:
        df['Time'] = pd.to_datetime(df['Time'], unit='ms')
    except:
        pass
        
    filename = f"real_trades_{eoa_address[:6]}.csv"
    df.to_csv(filename, index=False)
    
    print(f"🎉 成功！抓取到 {len(df)} 笔真实成交！")
    print(f"📂 数据已保存: {filename}")
    print("-" * 30)

if __name__ == "__main__":
    for wallet in TARGET_WALLETS:
        analyze_wallet(wallet)
        time.sleep(random.uniform(1, 3)) # 随机延迟