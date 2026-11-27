PLANTS = {
    "mint": {
        "name": "薄荷", "type": "香草", "icon": "🌿", "tone": "mint",
        "summary": "叶片带清香，摘心能促进分枝。根茎扩展快，适合自己住一盆。",
        "light": "日照或明亮半阴。盛夏下午如果叶片晒蔫，可以移到有遮阴的位置。",
        "feed": "生长期可以按说明用稀释的均衡肥。入冬生长变慢时停肥。",
        "seasons": ("回暖后可修剪、分株。", "热天多检查盆土，午后可适当遮阴。", "气温下降后按土壤干湿减少浇水。", "地上部分可能枯萎，保护盆土，避免冻透或积水。"),
        "caution": "单独盆栽，避免根茎抢占邻居的空间。",
        "water": "摸摸表土。开始变干就浇透，让多余的水流走。",
        "days": 2, "feed_days": 21, "source": "https://www.rhs.org.uk/herbs/containers",
    },
    "flytrap": {
        "name": "捕蝇草", "type": "食虫植物", "icon": "🪴", "tone": "peach",
        "summary": "夹叶靠触毛感知昆虫，喜欢明亮日照和低矿物质的水。",
        "light": "放在阳光充足的位置，刚换环境时逐步增加直晒。",
        "feed": "盆里无需施肥，有机会时它会自行捕虫。",
        "seasons": ("结束休眠后逐步恢复生长期的补水。", "经常查看水盘，避免介质干透。", "随降温和生长变慢，逐渐减少托盘存水。", "通常进入低温休眠，介质保持微湿，避免长期泡水和盆土冻透。"),
        "caution": "用雨水、蒸馏水或反渗透水，使用贫瘠的食虫植物介质。别逗夹子，也别喂人吃的食物。",
        "water": "检查介质与水盘，用雨水或蒸馏水补水。休眠时保持微湿即可。",
        "days": 1, "feed_days": 0, "source": "https://www.rhs.org.uk/plants/types/carnivorous/growing-guide",
    },
    "rosemary": {
        "name": "迷迭香", "type": "香草", "icon": "🌱", "tone": "blue",
        "summary": "针形叶带香气，喜欢阳光、通风和排水快的盆土。",
        "light": "多晒太阳，放在通风的位置。",
        "feed": "盆栽生长旺盛时可按说明少量施通用液肥，冷天或生长缓慢时停肥。",
        "seasons": ("新芽开始生长时可轻剪嫩枝。", "多通风，盆土干后再浇透。", "降温后减少浇水，连续降雨时给盆避雨。", "霜冻前保护盆栽，放在明亮、避冻且通风的位置。"),
        "caution": "使用有排水孔的盆。别让托盘积水，修剪时保留有叶的枝段。",
        "water": "盆土干了再浇透。土还湿的话明天再看。",
        "days": 4, "feed_days": 21, "source": "https://www.rhs.org.uk/advice/grow-your-own/containers/may-edible-container-idea/june-edible-container-idea",
    },
    "jade": {
        "name": "玉树", "type": "多肉", "icon": "🪴", "tone": "mint",
        "summary": "叶片肥厚，能储水。光照好时株形更紧凑。",
        "light": "喜欢充足光照，移动到阳光下时循序渐进，避免突然暴晒。",
        "feed": "生长期可按说明少量施多肉肥，冬季生长缓慢时停肥。",
        "seasons": ("回暖后适当增加光照和检查频率。", "闷热时保持通风，避开突然的强烈暴晒。", "降温后放在明亮处，按干湿调整浇水。", "避冻，延长浇水间隔。"),
        "caution": "用疏松透气的多肉介质，避免频繁浇水和托盘积水。",
        "water": "检查盆土，干燥后再浇透。盆底有积水就倒掉。",
        "days": 7, "feed_days": 30, "source": "https://mastergardener.extension.wisc.edu/files/2015/12/Crassula_ovata.pdf",
    },
    "scallion": {
        "name": "小葱", "type": "蔬菜", "icon": "🌾", "tone": "gold",
        "summary": "叶子中空直立，可剪叶做菜。葱白带根时可短期水培复长，长期收割适合土培。",
        "light": "放在明亮、有日照的地方。夏天很热时可给午后遮阴。",
        "feed": "土培生长期可按说明少量用蔬菜肥。短期清水复养无需施肥。",
        "seasons": ("气候温和时适合播种或分栽。", "土培防干，水培留意水质和烂根。", "气候转凉后仍可继续收割嫩叶。", "盆栽避强霜冻，低温时生长较慢。"),
        "caution": "水培时只让根部接触浅水，葱白别长期泡深水。水浑或有异味及时更换。",
        "water": "土培表土开始干时浇水，保持均匀湿润。",
        "days": 2, "feed_days": 21, "source": "https://www.rhs.org.uk/vegetables/salad-onions/grow-your-own",
    },
}

SEASONS = ("春", "夏", "秋", "冬")


def care_options(species, method):
    plant = PLANTS.get(species)
    options = {
        "water": ("检查浇水", plant["water"] if plant else "先检查土壤干湿，再决定是否浇水。", plant["days"] if plant else 0),
    }
    if method == "water":
        options = {"refresh": ("检查换水", "检查水位和水质，水浑或有异味时换水。", 2)}
    elif species != "flytrap":
        options["feed"] = ("检查施肥", plant["feed"] if plant else "先确认植物处在适合施肥的生长期。", plant["feed_days"] if plant else 0)
    return options

