"""오늘의 K-스토리 & 운세 — 정적 콘텐츠.

설화/위인 이야기와 운세 문구는 매번 LLM을 호출하지 않고 고정된 데이터에서
꺼내 쓴다. 여러 사용자가 동시에 봐도 같은 이야기를 봐야 하고(사실 검증 불필요한
저위험 콘텐츠), 운세 역시 재미용이라 굳이 API 비용을 들일 필요가 없다.
"""

import hashlib
from datetime import date

# 캐노니컬 키 → 카드 데이터. order는 목록 정렬 순서, free=True는 항상 잠금 해제된
# 스타터 카드(대기/해금 로직 없이 누구나 바로 읽을 수 있음).
STORIES: dict[str, dict] = {
    "sun_moon_siblings": {
        "order": 0,
        "free": True,
        "category": "folktale",
        "title": {"ko": "해와 달이 된 오누이", "en": "The Sun and Moon Siblings"},
        "summary": {
            "ko": "호랑이를 피해 하늘로 도망친 오누이가 해와 달이 된 이야기",
            "en": "Two siblings flee a tiger and become the sun and the moon",
        },
        "text": {
            "ko": (
                "옛날 어느 산골 마을에 홀어머니와 오누이가 살았어요. 어느 날 어머니가 "
                "떡을 팔러 고개를 넘다가 호랑이를 만났어요. 호랑이는 떡을 하나씩 빼앗아 "
                "먹으면서 \"떡 하나 주면 안 잡아먹지\"라고 했지만, 결국 어머니를 잡아먹고 "
                "어머니 옷을 입은 채 집으로 찾아갔어요.\n\n"
                "낯선 기척을 느낀 오누이는 문틈으로 호랑이의 발톱을 보고 어머니가 아니라는 "
                "걸 눈치챘어요. 둘은 뒷마당 우물가 큰 나무 위로 도망쳤고, 호랑이가 쫓아오자 "
                "하늘을 향해 빌었어요. \"하늘님, 우리를 살리시려거든 새 동아줄을 내려주시고, "
                "죽이시려거든 썩은 동아줄을 내려주세요.\" 하늘에서 튼튼한 동아줄이 내려와 "
                "오누이는 하늘로 올라갔고, 뒤따라 빈 오누이는 썩은 동아줄을 잡아 수수밭에 "
                "떨어졌다고 해요. 그래서 수숫대 밑동이 붉다는 이야기가 전해져요.\n\n"
                "하늘에 오른 오누이는 각각 해와 달이 되었어요. 처음엔 동생이 밤이 무서워 "
                "울자, 오빠가 낮에는 자기가 해가 되고 동생은 달이 되게 해주었다고도 하고, "
                "달이 된 누이가 사람들이 자신을 쳐다보는 게 부끄러워 빛을 강하게 뿜어 "
                "쳐다볼 수 없게 만들었다는 이야기도 함께 전해져요."
            ),
            "en": (
                "Long ago, in a mountain village, a widowed mother lived with her two "
                "children. One day, while crossing a mountain pass to sell rice cakes, she "
                "met a tiger. The tiger demanded a cake at each turn, saying \"Give me one "
                "and I won't eat you\" — but in the end it ate her anyway, put on her "
                "clothes, and went to her house pretending to be her.\n\n"
                "Sensing something was wrong, the siblings peeked through the door and saw "
                "the tiger's claws. They fled to a tall tree by the well, and as the tiger "
                "climbed after them, they prayed to the sky: \"Heaven, if you mean to save "
                "us, send down a new rope. If not, send a rotten one.\" A sturdy rope "
                "descended and lifted the siblings to the sky, while the tiger grabbed a "
                "rotten rope that snapped, sending it crashing into a sorghum field — which "
                "is why sorghum stalks are said to be red at the base to this day.\n\n"
                "Once in the sky, the siblings became the sun and the moon. One version says "
                "the younger sibling was afraid of the dark, so the older one became the sun "
                "and let her become the moon instead; another says the moon, embarrassed by "
                "everyone staring up at her, shone so brightly that no one could look at her "
                "directly anymore."
            ),
        },
    },
    "byeoljubujeon": {
        "order": 1,
        "free": False,
        "category": "folktale",
        "title": {"ko": "별주부전 (토끼전)", "en": "The Rabbit and the Turtle (Byeoljubujeon)"},
        "summary": {
            "ko": "용왕의 병을 고치러 토끼 간을 구하러 간 자라와 꾀 많은 토끼 이야기",
            "en": "A turtle sent to fetch a rabbit's liver to cure the Dragon King",
        },
        "text": {
            "ko": (
                "용궁의 용왕이 큰 병에 걸렸는데, 명약이라고는 오직 토끼의 간뿐이라는 "
                "말을 들었어요. 용왕은 신하들 중 자라(별주부)를 뭍으로 보내 토끼를 데려오게 "
                "했어요. 자라는 산속에서 토끼를 만나 \"용궁에 가면 벼슬도 주고 좋은 곳에서 "
                "살게 해주겠다\"고 꾀어 등에 태워 용궁으로 데려갔어요.\n\n"
                "용궁에 도착한 토끼는 그제야 자기 간을 빼먹으려 한다는 사실을 알고 크게 "
                "놀랐어요. 하지만 침착하게 \"제 간은 워낙 귀한 약이라 평소엔 몸 밖에 꺼내 "
                "산속 바위 위에 말려 둔다\"고 둘러댔어요. 용왕은 그 말을 믿고 자라에게 "
                "토끼를 다시 뭍으로 데려가 간을 가져오라고 시켰어요.\n\n"
                "뭍에 도착하자마자 토끼는 냅다 산속으로 도망쳤어요. \"간을 빼놓고 다니는 "
                "동물이 세상에 어디 있느냐\"며 자라를 놀리고는 유유히 사라졌다고 해요. "
                "이 이야기는 위기 앞에서도 침착하게 꾀를 내면 살길이 있다는 교훈으로 "
                "지금도 즐겨 이야기돼요."
            ),
            "en": (
                "The Dragon King of the sea fell gravely ill, and the only cure, his healers "
                "said, was a rabbit's liver. He sent his turtle minister, Byeoljubu, up to "
                "land to fetch one. The turtle found a rabbit in the mountains and lured it "
                "with promises of a fine title and a comfortable life in the undersea "
                "palace, carrying it back on his shell.\n\n"
                "Once inside the palace, the rabbit realized in horror that its liver was "
                "about to be cut out. Thinking fast, it calmly claimed that rabbits keep "
                "their livers outside their bodies, drying them on a rock in the mountains, "
                "and that its own liver was currently back on land. The Dragon King believed "
                "the story and ordered the turtle to carry the rabbit back to fetch it.\n\n"
                "The moment they reached the shore, the rabbit bolted into the mountains, "
                "laughing that no animal in the world keeps its liver lying around outside "
                "its body. The story is still told today as a lesson that quick wit can "
                "save you even in the most hopeless situation."
            ),
        },
    },
    "heungbu_nolbu": {
        "order": 2,
        "free": False,
        "category": "folktale",
        "title": {"ko": "흥부와 놀부", "en": "Heungbu and Nolbu"},
        "summary": {
            "ko": "제비 다리를 고쳐준 착한 흥부와 욕심 많은 형 놀부 이야기",
            "en": "A kind brother, a greedy one, and a swallow who repays a favor",
        },
        "text": {
            "ko": (
                "옛날 형제가 있었어요. 형 놀부는 부모의 재산을 혼자 다 차지하고 동생 "
                "흥부를 내쫓았어요. 가난했지만 마음씨 착한 흥부는 어느 날 다리가 부러진 "
                "제비를 발견하고 정성껏 치료해 날려 보냈어요.\n\n"
                "이듬해 봄, 그 제비가 박씨 하나를 물어다 주었어요. 흥부가 심어 기른 박에서 "
                "쌀과 금은보화가 쏟아져 나와 흥부네는 큰 부자가 되었어요. 소문을 들은 "
                "놀부는 일부러 제비 다리를 부러뜨렸다가 고쳐준 뒤 박씨를 받아 심었는데, "
                "놀부의 박에서는 도깨비와 벌이 나와 재산을 다 빼앗기고 말았어요.\n\n"
                "결국 놀부는 크게 뉘우쳤고, 흥부는 형을 원망하지 않고 재산을 나눠주며 "
                "함께 살았다고 해요. 착하게 살면 복이 오고, 욕심을 부리면 화를 입는다는 "
                "교훈을 담은 대표적인 한국 옛이야기예요."
            ),
            "en": (
                "There once were two brothers. The elder, Nolbu, seized their parents' "
                "entire inheritance and threw his younger brother Heungbu out of the house. "
                "Poor but kind-hearted, Heungbu one day found a swallow with a broken leg "
                "and nursed it carefully back to health before setting it free.\n\n"
                "The next spring, that swallow returned carrying a single gourd seed. "
                "Heungbu planted it, and when the gourd grew and split open, it poured out "
                "rice and treasure, making his family wealthy overnight. Hearing this, "
                "Nolbu deliberately broke a swallow's leg just so he could \"heal\" it and "
                "receive a seed of his own — but when his gourd split open, goblins and "
                "swarms of bees poured out instead, stripping him of everything he owned.\n\n"
                "Nolbu was left deeply repentant, and Heungbu, bearing no grudge, shared his "
                "fortune with his brother so they could live together again. It's one of "
                "Korea's best-loved folktales, teaching that kindness is rewarded and greed "
                "brings ruin."
            ),
        },
    },
    "kongjwi_patjwi": {
        "order": 3,
        "free": False,
        "category": "folktale",
        "title": {"ko": "콩쥐팥쥐", "en": "Kongjwi and Patjwi"},
        "summary": {
            "ko": "계모와 이복동생의 구박을 이겨내고 행복을 찾은 콩쥐 이야기",
            "en": "A Korean Cinderella-like tale of kindness overcoming cruelty",
        },
        "text": {
            "ko": (
                "콩쥐는 어릴 때 어머니를 여의고 계모와 이복동생 팥쥐와 함께 살았어요. "
                "계모는 콩쥐에게만 힘든 일을 시키고 팥쥐만 예뻐했어요. 나무 호미로 돌밭을 "
                "매라거나, 밑 빠진 독에 물을 채우라는 등 콩쥐에게 불가능해 보이는 일들을 "
                "시켰지만, 그때마다 두꺼비와 참새 같은 동물들이 나타나 콩쥐를 도와주었어요.\n\n"
                "마을 잔치에 가고 싶었지만 계모가 또 어려운 일을 시켜 갈 수 없었던 콩쥐는 "
                "동물들의 도움으로 일을 끝내고 선녀가 준 옷과 꽃신을 신고 잔치에 갔어요. "
                "급히 돌아가다 꽃신 한 짝을 잃어버렸는데, 그 신발을 주운 감사(고을 원님)가 "
                "신발 주인을 찾아 콩쥐를 아내로 맞이했다고 해요.\n\n"
                "서양의 신데렐라와 닮은 구조로 자주 비교되는 이야기지만, 두꺼비·참새 등 "
                "자연물의 도움이라는 한국적인 색채가 담겨 있는 것이 특징이에요."
            ),
            "en": (
                "Kongjwi lost her mother young and grew up with a cruel stepmother and a "
                "stepsister, Patjwi, who was always favored. The stepmother gave Kongjwi "
                "impossible chores — weeding a rocky field with a wooden hoe, filling a "
                "jar with a hole in the bottom — but each time, animals like a toad or a "
                "flock of sparrows appeared to help her finish.\n\n"
                "When a village feast came around and her stepmother again tried to keep "
                "her home with more chores, the animals helped Kongjwi finish in time, and "
                "a heavenly maiden gave her fine clothes and flower-embroidered shoes to "
                "wear. Rushing home from the feast, she lost one shoe — which was later "
                "found by the local magistrate, who searched for its owner and made "
                "Kongjwi his wife.\n\n"
                "The story is often compared to Cinderella for its shape, but its distinctly "
                "Korean touch is in how nature itself — toads, sparrows, the land — steps in "
                "to help the kind and the wronged."
            ),
        },
    },
    "sejong": {
        "order": 4,
        "free": False,
        "category": "figure",
        "title": {"ko": "세종대왕", "en": "King Sejong the Great"},
        "summary": {
            "ko": "한글을 창제한 조선의 4대 왕, 백성을 위한 정치를 펼친 성군",
            "en": "The Joseon king who created Hangul and ruled for the people",
        },
        "text": {
            "ko": (
                "세종대왕(1397~1450)은 조선의 4대 왕으로, 한국 역사에서 가장 존경받는 "
                "인물 중 한 명이에요. 당시 백성들은 어려운 한자를 배우지 못해 글을 읽고 "
                "쓰지 못하는 경우가 많았어요. 세종대왕은 \"백성이 쉽게 배워 날마다 쓰기에 "
                "편하게 하고자 한다\"며 학자들과 함께 소리 나는 대로 쓸 수 있는 새로운 "
                "문자, 훈민정음(오늘날의 한글)을 만들어 1446년에 반포했어요.\n\n"
                "한글 외에도 세종대왕은 과학·농업·군사 분야에서 큰 업적을 남겼어요. "
                "해시계 앙부일구, 물시계 자격루, 강우량을 재는 측우기 같은 발명품이 이 "
                "시기에 만들어졌고, 장영실 같은 인재를 신분에 관계없이 등용해 함께 "
                "일했어요.\n\n"
                "지금도 한글날(10월 9일)은 세종대왕의 한글 창제를 기념하는 국경일이고, "
                "그의 초상은 만원권 지폐와 서울 광화문 광장의 동상으로도 만날 수 있어요."
            ),
            "en": (
                "King Sejong (1397–1450), the fourth king of Joseon, is one of the most "
                "revered figures in Korean history. In his time, ordinary people had no "
                "practical way to read or write, since literacy required years of study in "
                "Chinese characters. Wanting a script \"easy for the people to learn and use "
                "every day,\" Sejong worked with scholars to create Hunminjeongeum — today's "
                "Hangul — a phonetic alphabet, and promulgated it in 1446.\n\n"
                "Beyond Hangul, Sejong's reign produced remarkable advances in science, "
                "agriculture, and defense: the sundial (angbu-ilgu), the water clock "
                "(jagyeongnu), and the world's first standardized rain gauge (cheugugi) were "
                "all developed under his rule, often by talented commoners like the engineer "
                "Jang Yeong-sil, whom Sejong promoted regardless of social class.\n\n"
                "Hangul Day (October 9) still celebrates his creation of the alphabet, and "
                "his portrait appears on the 10,000-won banknote, with a statue of him "
                "standing at Gwanghwamun Square in Seoul."
            ),
        },
    },
    "yi_sunsin": {
        "order": 5,
        "free": False,
        "category": "figure",
        "title": {"ko": "이순신 장군", "en": "Admiral Yi Sun-sin"},
        "summary": {
            "ko": "임진왜란에서 거북선으로 조선 수군을 이끈 명장",
            "en": "The naval commander who used turtle ships to defend Korea",
        },
        "text": {
            "ko": (
                "이순신(1545~1598)은 조선 중기의 무신으로, 1592년 임진왜란이 일어나자 "
                "조선 수군을 이끌고 연전연승을 거둔 명장이에요. 특히 철갑을 "
                "두르고 지붕에 칼과 송곳을 꽂아 적선이 배 위로 오르지 못하게 만든 거북선을 "
                "실전에 활용한 것으로 유명해요.\n\n"
                "가장 유명한 전투는 1597년 명량해전이에요. 겨우 배 12척으로 적 "
                "함대 133척을 상대해야 했던 절체절명의 상황에서, 이순신은 전투를 앞두고 "
                "병사들에게 \"살고자 하면 죽을 것이고, 죽고자 하면 살 것이다\"(필생즉사 "
                "필사즉생)라며 결의를 다졌고, 좁은 물목의 빠른 물살을 이용한 전술로 대승을 "
                "거두었어요. 이때 조정에 올린 \"신에게는 아직 열두 척의 배가 있습니다\"라는 "
                "말은 오늘날까지도 어려움 앞에서 포기하지 않는 정신의 상징으로 자주 "
                "인용돼요.\n\n"
                "이순신은 마지막 전투인 노량해전에서 전사했지만, 그가 지켜낸 바다 덕분에 "
                "조선은 나라를 지킬 수 있었어요. 그의 일기인 《난중일기》는 오늘날까지 "
                "전해지며 유네스코 세계기록유산으로도 등재되어 있어요."
            ),
            "en": (
                "Yi Sun-sin (1545–1598) was a Joseon naval commander who led Korea's fleet "
                "to victory after victory when the Imjin War broke out in 1592. He is "
                "especially remembered for deploying the geobukseon (\"turtle ship\") — an "
                "armored warship with spikes on its roof that made it nearly impossible for "
                "enemy soldiers to board.\n\n"
                "His most famous victory came at the Battle of Myeongnyang in 1597, where "
                "he faced an enemy fleet of 133 warships with only 12 of his own. Before the "
                "battle, he rallied his troops with the words \"Those who seek to live shall "
                "die, and those who are willing to die shall live,\" then used the narrow "
                "strait's fierce currents to turn near-certain defeat into a stunning win. "
                "His report to the king around this time — \"I still have twelve ships\" — "
                "is still quoted today as a symbol of refusing to give up in the face of "
                "overwhelming odds.\n\n"
                "Yi was killed in his final battle at Noryang, but the waters he defended "
                "held, and Joseon survived the war. His wartime diary, the Nanjung Ilgi, "
                "survives to this day and is registered as a UNESCO Memory of the World."
            ),
        },
    },
    "aegukga": {
        "order": 6,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "애국가",
            "en": "Aegukga (The National Anthem)",
        },
        "summary": {
            "ko": "동해물과 백두산이 마르고 닳도록 — 한국인의 마음을 담은 노래",
            "en": "Korea's anthem, sung with pride from schoolyards to Olympic podiums",
        },
        "text": {
            "ko": (
                "애국가는 한국의 국가로, \"동해물과 백두산이 마르고 닳도록 하느님이 "
                "보우하사 우리나라 만세\"로 시작해요. 100년 가까이 한국인과 함께해 "
                "온 노래로, 지금의 가사와 곡조 모두 오랜 시간에 걸쳐 자리 잡았어요.\n\n"
                "가사에 나오는 동해와 백두산, 무궁화는 실제 지명이자 꽃 이름이면서 "
                "동시에 한국인의 마음속 고향을 상징해요. 4절 후렴 \"무궁화 삼천리 "
                "화려강산 대한사람 대한으로 길이 보전하세\"에는 나라가 오래도록 "
                "평안하길 바라는 마음이 담겨 있어요.\n\n"
                "학교 조회나 국경일 기념식뿐 아니라, 축구·야구 같은 국제 경기가 "
                "시작되기 전에도 늘 애국가가 울려 퍼져요. 자국 선수단이 나서는 경기 "
                "전에 국가를 연주하는 건 전 세계 공통의 관례지만, 한국인에게는 그 몇 "
                "초가 유난히 뭉클한 순간이에요 — 응원하는 마음과 나라에 대한 자부심이 "
                "함께 차오르는 순간이거든요.\n\n"
                "그래서 외국인 방문객이 이 노래를 배워서 함께 불러준다면, 그건 절대 "
                "이상하거나 나서는 행동이 아니에요. 오히려 한국 사람들은 그 모습에서 "
                "단순한 예의를 넘어 자신들의 역사와 정체성을 진심으로 존중받았다고 "
                "느껴요. 마치 우리가 다른 나라에 가서 그 나라 국가를 한 소절이라도 "
                "따라 부르면 현지인들이 뭉클해하는 것과 같은 마음이에요. 국가를 함께 "
                "부르는 건 언어를 배우는 것과는 또 다른, 마음으로 건네는 인사예요."
            ),
            "en": (
                "Aegukga (\"The Patriotic Song\") is Korea's national anthem, opening "
                "with the line \"Until that day when Baekdu Mountain is worn away and "
                "the East Sea's waters run dry, God protect and preserve our country.\" "
                "It's been part of Korean life for nearly a century, its words and "
                "melody both settling into their current form over many decades, sung "
                "at every school assembly and national holiday.\n\n"
                "The East Sea, Baekdu Mountain, and the mugunghwa (rose of Sharon) named "
                "in the lyrics are real places and a real flower, but they also stand in "
                "for something more — the homeland every Korean carries in their heart. "
                "The final refrain, \"Let the mugunghwa bloom across three thousand ri of "
                "splendid rivers and mountains, may the Korean people prosper forever,\" "
                "is simply a wish for lasting peace.\n\n"
                "Aegukga is played not only at school assemblies and national holidays, "
                "but before nearly every international match Korea's national teams "
                "play — football, baseball, and beyond. Playing a national anthem before "
                "a match is standard practice worldwide, but for Koreans, those few "
                "seconds carry extra weight, a swell of pride and support for the team "
                "about to compete.\n\n"
                "So if a foreign visitor learns this song and sings along, it's never "
                "seen as strange or out of place. Koreans feel it as something beyond "
                "politeness — their history and identity being genuinely respected. It's "
                "the same feeling you'd get traveling abroad and hearing a local hum "
                "along to your own country's anthem. Singing a country's anthem together "
                "is a different kind of greeting than learning its language: it's a "
                "greeting made with the heart."
            ),
        },
    },
    "arirang": {
        "order": 7,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "아리랑",
            "en": "Arirang",
        },
        "summary": {
            "ko": "한 맺힌 마음을 넘어 희망으로 — 한국인의 정(情)이 담긴 민요",
            "en": "Korea's best-loved folk song, carrying centuries of sorrow and resilience",
        },
        "text": {
            "ko": (
                "아리랑은 \"아리랑 아리랑 아라리요, 아리랑 고개로 넘어간다\"로 시작하는 "
                "한국의 대표 민요예요. 최소 수백 년간 입에서 입으로 전해져 왔고, "
                "지역마다 가락과 사설이 조금씩 달라 정선아리랑·진도아리랑·밀양아리랑 "
                "등 수십 가지 버전이 있어요. 2012년에는 유네스코 인류무형문화유산으로 "
                "등재되기도 했어요.\n\n"
                "'아리랑'이라는 말 자체의 어원에는 여러 가설이 있는데, 그중 가장 유력한 "
                "건 '아리다'에서 왔다는 설이에요. 다른 아리랑 가사 중에 \"나를 버리고 "
                "가시는 님은 십리도 못 가서 발병난다\"는 구절이 있는데, 떠나는 임을 "
                "원망 아닌 원망으로 붙잡으면서 '사랑 때문에 마음이 아리고 쓰리다'는 "
                "노래 전체의 주제와 이 어원이 정확히 통해요. 게다가 한국어에서 "
                "의성어·의태어가 동사(용언)에서 소리나 느낌을 따 만들어지는 방식과도 "
                "똑같아서, 언어학적으로도 가장 자연스러운 설명으로 꼽혀요.\n\n"
                "가사 속 \"아리랑 고개\"를 넘는 이야기는 사랑하는 사람과의 이별, 고된 "
                "삶, 그리고 그걸 견뎌내는 마음을 은유해요. 한국인들은 이 노래에 담긴 "
                "슬픔과 그리움, 그리고 그걸 넘어서려는 힘을 한 단어로 \"한(恨)\"이라고 "
                "불러요 — 슬프기만 한 게 아니라 그 슬픔을 삭이고 살아내는 마음이에요.\n\n"
                "그만큼 오래, 그만큼 널리 사랑받아 온 노래라서 지금도 남북한이 함께 "
                "국제 경기에 나설 때 공동응원가로 쓰이기도 해요. 아리랑을 안다는 건 "
                "한국인의 슬픔과 회복력을 동시에 이해한다는 뜻이에요."
            ),
            "en": (
                "Arirang is Korea's best-known folk song, opening with the refrain "
                "\"Arirang, arirang, arariyo — I'm crossing over Arirang Pass.\" It has "
                "been passed down by word of mouth for at least several centuries, taking "
                "on dozens of regional forms — Jeongseon Arirang, Jindo Arirang, Miryang "
                "Arirang, and more. In 2012, it was inscribed on UNESCO's Representative "
                "List of the Intangible Cultural Heritage of Humanity.\n\n"
                "The word \"Arirang\" itself has a few competing theories about where it "
                "came from, and the most widely accepted one traces it to arida (아리다) "
                "— the Korean word for a stinging, aching pain. One well-known Arirang "
                "verse goes, \"The one who abandons me and leaves won't make it four "
                "kilometers before their feet give out\" — a not-quite-a-curse aimed at a "
                "departing lover — and that lines up perfectly with the song's real "
                "theme: a heart that aches and stings from love. It also matches, almost "
                "exactly, the way Korean forms its onomatopoeia and mimetic words — "
                "deriving a word for a sound or feeling straight from a verb stem — which "
                "is why linguists consider it the most natural explanation.\n\n"
                "The image of crossing \"Arirang Pass\" is a metaphor for parting from "
                "someone you love, for a hard life, and for the quiet strength it takes "
                "to endure it. Koreans have a single word for the sorrow and longing "
                "woven through this song — han (한) — which isn't just sadness, but the "
                "feeling of carrying that sadness and living on anyway.\n\n"
                "It's been loved for so long and so widely that, to this day, it's the "
                "song North and South Korea use as a joint anthem whenever their "
                "athletes compete together internationally. To know Arirang is to "
                "understand something true about both Korean sorrow and Korean "
                "resilience."
            ),
        },
    },
    "taekwondo_spirit": {
        "order": 8,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "태권도",
            "en": "Taekwondo",
        },
        "summary": {
            "ko": "태풍같은 발차기, 바위같은 주먹 — 힘을 다스리는 다섯 가지 정신",
            "en": "Typhoon kicks, boulder fists — the five tenets behind Korea's martial art",
        },
        "text": {
            "ko": (
                "태권도(跆拳道)라는 이름 석 자에는 영혼을 깨우는 세 가지 몸짓이 "
                "담겨 있어요.\n\n"
                "태(跆) — 발. 원래 뜻은 \"밟고, 뛰고, 차다\"예요. 비유하면 태풍처럼 "
                "힘 있게 뛰어 차는 발이에요. 🌪️\n\n"
                "권(拳) — 주먹. 원래 뜻은 \"주먹으로 지르고 막다\"예요. 비유하면 "
                "바위처럼 단단하고 강한 주먹이에요. 🪨\n\n"
                "도(道) — 길. 원래 뜻은 \"인간의 길, 도리\"예요. 비유하면 인간이 "
                "가야 할 옳은 길이에요. 🛣️\n\n"
                "태풍 같은 발차기와 바위 같은 주먹이 눈에 띄지만, 태권도의 진짜 "
                "핵심은 그 힘을 함부로 쓰지 않고 다스려서 \"옳은 길\"로 가는 데 "
                "있어요. 그래서 도복을 입고 가장 먼저 배우는 건 발차기가 아니라 "
                "인사예요.\n\n"
                "태권도에는 다섯 가지 정신, 오대 정신이 있어요 — 예의(禮儀, 서로를 "
                "존중하는 태도), 염치(廉恥, 부끄러움을 아는 마음), 인내(忍耐, 힘든 "
                "순간을 견디는 힘), 극기(克己, 스스로를 다스리는 것), 그리고 "
                "백절불굴(百折不屈, 백 번 꺾여도 굽히지 않는 정신)이에요. 한국 아이들은 "
                "어린 시절 태권도장에서 발차기보다 이 다섯 가지를 먼저, 그리고 더 오래 "
                "배워요.\n\n"
                "2000년 시드니 올림픽에서 정식 종목이 된 뒤로 태권도는 전 세계 수천만 "
                "명이 수련하는 스포츠가 됐지만, 한국인에게는 여전히 몸으로 배우는 인성 "
                "교육이에요. 힘이 세지는 것보다, 그 힘을 언제 쓰지 않을지 아는 사람이 "
                "되는 것 — 그게 태권도가 가르치는 올바른 길이에요."
            ),
            "en": (
                "The three characters in the name Taekwondo (跆拳道) each carry a "
                "gesture meant to awaken something in the spirit.\n\n"
                "Tae (跆) — Foot. Literally, \"to stomp, jump, and kick.\" As metaphor, "
                "a leap and kick as powerful as a typhoon. 🌪️\n\n"
                "Kwon (拳) — Fist. Literally, \"a hand or fist used for striking and "
                "blocking.\" As metaphor, a fist as solid and unbreakable as a rock. 🪨\n\n"
                "Do (道) — Way. Literally, \"the path, way, or discipline of life.\" As "
                "metaphor, the righteous path that a human being should walk. 🛣️\n\n"
                "Typhoon-fast kicks and boulder-heavy punches are the most visible "
                "parts, but the real core of taekwondo is learning to control that power "
                "rather than unleash it carelessly, so it leads somewhere — down the "
                "righteous \"Way.\" That's why the very first thing anyone learns in a "
                "dobok (uniform) isn't a kick — it's how to bow.\n\n"
                "Taekwondo is built around five tenets: courtesy (respecting others), "
                "integrity (knowing right from wrong), perseverance (enduring hard "
                "moments), self-control (mastering yourself before anything else), and an "
                "indomitable spirit (refusing to give up no matter how many times you "
                "fall). Korean children who grow up training at a taekwondo gym learn "
                "these five things before — and for far longer than — they learn how to "
                "kick.\n\n"
                "Since becoming an official Olympic sport at the 2000 Sydney Games, "
                "taekwondo has grown into something tens of millions of people around the "
                "world now practice — but for Koreans, it's still character education "
                "taught through the body. Getting stronger was never really the goal; "
                "becoming someone who knows when *not* to use that strength is. That's "
                "the way taekwondo teaches."
            ),
        },
    },
    "jindo_dog": {
        "order": 9,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "진돗개",
            "en": "The Jindo Dog",
        },
        "summary": {
            "ko": "한번 정한 주인은 끝까지 — 충성심으로 천연기념물이 된 한국 토종개",
            "en": "Once loyal, loyal for life — Korea's native dog breed and national treasure",
        },
        "text": {
            "ko": (
                "진돗개는 전라남도 진도에서 유래한 한국 토종 개예요. 영리하고 "
                "용맹하며, 무엇보다 한번 주인을 정하면 끝까지 따르는 충성심으로 "
                "유명해서 1962년 국가 천연기념물 53호로 지정되었어요.\n\n"
                "진돗개의 충성심을 보여주는 실화로 1993년 '돌아온 백구' 이야기가 "
                "유명해요. 진도에서 대전으로 팔려간 진돗개 백구는 새 주인 집에서 "
                "지내다 7개월 만에 탈출해, 300km가 넘는 거리를 걸어 원래 주인이 "
                "있는 진도까지 돌아왔어요. 그 사이 새끼를 낳았다는 이야기까지 "
                "더해지며 전국적인 화제가 됐고, 지금도 진도에는 백구를 기리는 "
                "동상이 남아 있어요.\n\n"
                "이렇게 한 주인만을 향한 마음이 유별나다 보니, 진돗개는 다른 "
                "사람에게는 쉽게 곁을 주지 않는 개로도 잘 알려져 있어요. 그래서 "
                "오늘날 한국에서 진돗개는 그저 귀여운 반려견을 넘어, 변치 않는 "
                "의리와 충성을 뜻하는 이름으로 통해요."
            ),
            "en": (
                "The Jindo dog is a native Korean breed originating from Jindo Island "
                "in South Jeolla Province. Intelligent and brave, it's best known for "
                "an intense loyalty to a single owner — devotion so strong that the "
                "breed was designated South Korea's Natural Monument No. 53 in 1962.\n\n"
                "The story that best captures this loyalty is the true tale of Baekgu, "
                "\"the dog who came home,\" from 1993. Sold from Jindo Island to a new "
                "owner nearly 300 kilometers away in Daejeon, Baekgu escaped seven "
                "months later and walked the entire way back to her original owner on "
                "Jindo — reportedly giving birth to a litter of puppies somewhere along "
                "the journey. The story became national news, and a statue honoring "
                "Baekgu still stands on Jindo Island today.\n\n"
                "That single-minded devotion also means Jindo dogs are famous for not "
                "warming up easily to anyone but their one owner. Because of stories "
                "like Baekgu's, the Jindo dog has come to mean something beyond just a "
                "beloved pet in Korea — it stands for loyalty that never wavers."
            ),
        },
    },
    "gumiho": {
        "order": 10,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "구미호",
            "en": "Gumiho, the Nine-Tailed Fox",
        },
        "summary": {
            "ko": "간을 빼먹는 무서운 요괴에서 사랑스러운 주인공까지 — 아홉 꼬리 여우 이야기",
            "en": "From liver-eating menace to beloved lead — Korea's nine-tailed fox spirit",
        },
        "text": {
            "ko": (
                "구미호는 꼬리가 아홉 개 달린 여우 요괴로, 아주 오래전부터 한국 "
                "설화에 전해 내려와요. 대개 아름다운 여인으로 둔갑해 남자를 유혹한 "
                "뒤 사람이 되기 위해 간을 빼먹는다는 이야기로 잘 알려져 있어요. "
                "정체를 들키지 않고 정해진 기간 동안 사람 간을 일정 개수 이상 "
                "먹어야 완전한 인간이 될 수 있다는 조건이 붙는 경우가 많아서, "
                "무섭기만 한 게 아니라 '인간이 되고 싶었던 존재의 슬픔'도 함께 "
                "담겨 있어요.\n\n"
                "이 이야기를 한국인 전체에게 각인시킨 건 1977년부터 방영된 TV "
                "드라마 〈전설의 고향〉이에요. 여름밤마다 방영되며 몇 세대에 걸쳐 "
                "\"여름=구미호 무서운 이야기\"라는 공식을 만들었어요. 이후 구미호는 "
                "공포의 대상에서 점점 사랑스럽고 안타까운 캐릭터로 재해석되기 "
                "시작해서, 〈내 여자친구는 구미호〉(2010)나 〈구미호뎐〉(2020) 같은 "
                "드라마에서는 인간을 사랑하게 된 구미호가 주인공으로 등장해요.\n\n"
                "사실 아홉 꼬리 여우 이야기는 한국만의 것은 아니고, 동아시아 여러 "
                "나라에 비슷한 형태로 전해져요. 중국 고전 《산해경》에는 원래 "
                "태평성대를 상징하는 상서로운 짐승으로 등장하고, 일본에는 "
                "다마모노마에(玉藻前)라는 이름난 여우 요괴 이야기가 따로 전해 "
                "내려와요. 같은 뿌리에서 출발한 이야기가 나라마다 전혀 다른 "
                "색깔로 자라난 셈이에요.\n\n"
                "그래서 구미호는 오늘날에도 한국 드라마와 영화에서 계속 새롭게 "
                "태어나는 캐릭터예요. 무서운 요괴이면서 동시에 사랑받고 싶어 "
                "하는 존재라는 이 모순적인 매력이, 세대가 바뀌어도 구미호 "
                "이야기가 꾸준히 사랑받는 이유예요."
            ),
            "en": (
                "Gumiho is a fox spirit with nine tails that has appeared in Korean "
                "folklore for centuries. It's best known for shape-shifting into a "
                "beautiful woman who seduces men and eats their livers in order to "
                "become fully human. In many versions, she must do this a set number "
                "of times over a set period without being discovered — a condition "
                "that makes the story more than just scary; it's also the story of a "
                "creature desperately wanting to become human.\n\n"
                "What burned this story into the national memory was the TV series "
                "Jeonseol-ui Gohyang (\"Hometown of Legends\"), which aired starting in "
                "1977. Broadcast every summer night, it became a generational ritual — "
                "summer meant gumiho scare stories. Over time, gumiho shifted from pure "
                "horror into a more sympathetic, even lovable figure: in shows like My "
                "Girlfriend Is a Gumiho (2010) and Tale of the Nine-Tailed (2020), a "
                "gumiho who has fallen in love with a human becomes the lead "
                "character.\n\n"
                "The nine-tailed fox isn't unique to Korea — similar figures appear "
                "across East Asia. In the Chinese classic Shan Hai Jing, it originally "
                "appears as an auspicious creature, a sign of a peaceful and prosperous "
                "reign. Japan has its own well-known fox spirit legend, Tamamo-no-Mae. "
                "The same root story simply grew into very different shapes in each "
                "place.\n\n"
                "That's why gumiho keeps being reborn in Korean dramas and films today. "
                "A fearsome spirit that also just wants to be loved — that contradiction "
                "is exactly why the story keeps resonating, generation after "
                "generation."
            ),
        },
    },
}

FREE_STORY_KEY = "sun_moon_siblings"
UNLOCK_WAIT_HOURS = 24

FORTUNES: dict[str, dict[str, str]] = {
    "fortune_01": {"ko": "오늘은 낯선 골목에서 뜻밖의 맛집을 발견할 운이에요 🍜", "en": "Today you'll stumble on a hidden gem down an unfamiliar alley 🍜"},
    "fortune_02": {"ko": "작은 친절을 베풀면 곱절로 돌아오는 하루예요 🐯", "en": "A small kindness you give today comes back doubled 🐯"},
    "fortune_03": {"ko": "망설이던 일을 시작하기 딱 좋은 날이에요 ✨", "en": "Today's a great day to finally start that thing you've been putting off ✨"},
    "fortune_04": {"ko": "오늘 만나는 사람과의 대화가 좋은 인연으로 이어질 거예요 🍀", "en": "A conversation today could grow into a good connection 🍀"},
    "fortune_05": {"ko": "지갑 사정이 넉넉해지는 좋은 소식이 있을 수 있어요 💰", "en": "Good financial news may come your way today 💰"},
    "fortune_06": {"ko": "평소 안 가본 길로 가보면 재밌는 일이 생겨요 🗺️", "en": "Take a street you've never walked — something fun awaits 🗺️"},
    "fortune_07": {"ko": "오늘은 실수해도 웃어넘길 수 있는 여유로운 날이에요 😄", "en": "Today, mistakes are easy to laugh off — stay relaxed 😄"},
    "fortune_08": {"ko": "몸이 보내는 신호에 귀 기울이면 컨디션이 좋아져요 🌿", "en": "Listen to your body today and your energy will pick up 🌿" },
    "fortune_09": {"ko": "오랜만에 연락한 사람에게서 반가운 소식이 와요 📩", "en": "Someone you haven't heard from in a while will bring good news 📩"},
    "fortune_10": {"ko": "오늘 산 물건이 두고두고 마음에 들 거예요 🛍️", "en": "Something you buy today will turn out to be a great find 🛍️"},
    "fortune_11": {"ko": "혼자만의 시간이 오늘따라 큰 힘이 되어줘요 🌙", "en": "Some quiet time alone will recharge you more than usual today 🌙"},
    "fortune_12": {"ko": "생각보다 빨리 일이 풀리는 하루예요 🎯", "en": "Things fall into place faster than you expect today 🎯"},
    "fortune_13": {"ko": "날씨 좋은 날 밖으로 나가면 기분이 확 풀려요 ☀️", "en": "Step outside on a nice day today — your mood will lift instantly ☀️"},
    "fortune_14": {"ko": "오늘 먹는 한 끼가 하루 전체를 기분 좋게 만들어요 🍚", "en": "One good meal today sets the tone for the whole day 🍚"},
    "fortune_15": {"ko": "누군가에게 받은 도움을 오늘 갚게 될 기회가 생겨요 🤝", "en": "You'll get a chance to return a favor you owe someone 🤝"},
    "fortune_16": {"ko": "오늘 배운 한 마디가 여행을 훨씬 편하게 만들어줘요 🐯", "en": "One new phrase you learn today will make travel a lot easier 🐯"},
}


def get_today_fortune(device_id: str, lang: str = "en") -> dict[str, str]:
    """기기ID+날짜로 결정적 선택 — 같은 기기는 하루 종일 같은 운세를 봄."""
    seed = f"{device_id}:{date.today().isoformat()}"
    digest = hashlib.sha256(seed.encode()).hexdigest()
    keys = sorted(FORTUNES.keys())
    idx = int(digest, 16) % len(keys)
    key = keys[idx]
    entry = FORTUNES[key]
    return {"key": key, "text": entry.get(lang, entry["en"])}
