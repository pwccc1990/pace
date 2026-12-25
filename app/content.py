"""种子内容库：80 词（A1–C1）、20 道语法题（10 个技能点）、6 段对话、15 句跟读句。

来源说明：全部为项目自写的示例内容（非搬运任何词书或真题），
词条结构参考开源词典 ECDICT 的字段设计（MIT）；上线前应替换/扩充为
经校验的批量内容（见 README「内容来源与许可」）。
"""
from . import repo

CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]

# (word, phonetic, pos, zh, example, cefr, topic)
_W = [
    ("water", "/ˈwɔːtə/", "n", "水", "Could I have some water, please?", "A1", "daily"),
    ("family", "/ˈfæməli/", "n", "家庭；家人", "My family lives in a small town.", "A1", "daily"),
    ("breakfast", "/ˈbrekfəst/", "n", "早餐", "I usually have breakfast at seven.", "A1", "food"),
    ("school", "/skuːl/", "n", "学校", "The school is near my home.", "A1", "study"),
    ("friend", "/frend/", "n", "朋友", "She is my best friend.", "A1", "social"),
    ("house", "/haʊs/", "n", "房子", "Their house has a big garden.", "A1", "daily"),
    ("weather", "/ˈweðə/", "n", "天气", "The weather is nice today.", "A1", "travel"),
    ("ticket", "/ˈtɪkɪt/", "n", "票", "I bought two tickets for the train.", "A1", "travel"),
    ("market", "/ˈmɑːkɪt/", "n", "市场", "We buy fresh fruit at the market.", "A1", "food"),
    ("doctor", "/ˈdɒktə/", "n", "医生", "The doctor works at this clinic.", "A1", "health"),
    ("morning", "/ˈmɔːnɪŋ/", "n", "早晨", "I go running every morning.", "A1", "daily"),
    ("phone", "/fəʊn/", "n", "手机；电话", "My phone is out of battery.", "A1", "tech"),
    ("journey", "/ˈdʒɜːni/", "n", "旅程", "The journey takes about three hours.", "A2", "travel"),
    ("schedule", "/ˈʃedjuːl/", "n", "日程安排", "My schedule is full this week.", "A2", "work"),
    ("receipt", "/rɪˈsiːt/", "n", "收据", "Keep the receipt in case you want a refund.", "A2", "social"),
    ("appointment", "/əˈpɔɪntmənt/", "n", "预约", "I have a dentist appointment at three.", "A2", "health"),
    ("colleague", "/ˈkɒliːɡ/", "n", "同事", "My colleague helped me with the report.", "A2", "work"),
    ("luggage", "/ˈlʌɡɪdʒ/", "n", "行李", "You can leave your luggage at the hotel.", "A2", "travel"),
    ("library", "/ˈlaɪbrəri/", "n", "图书馆", "I borrowed this book from the library.", "A2", "study"),
    ("hobby", "/ˈhɒbi/", "n", "爱好", "Photography has become my new hobby.", "A2", "social"),
    ("vegetable", "/ˈvedʒtəbl/", "n", "蔬菜", "Fresh vegetables are good for you.", "A2", "food"),
    ("medicine", "/ˈmedsn/", "n", "药", "Take the medicine after meals.", "A2", "health"),
    ("cheap", "/tʃiːp/", "adj", "便宜的", "This restaurant is cheap but delicious.", "A2", "food"),
    ("borrow", "/ˈbɒrəʊ/", "v", "借（入）", "Can I borrow your charger for a minute?", "A2", "social"),
    ("arrive", "/əˈraɪv/", "v", "到达", "We arrived at the hotel late at night.", "A2", "travel"),
    ("foreign", "/ˈfɒrən/", "adj", "外国的", "She speaks three foreign languages.", "A2", "study"),
    ("simple", "/ˈsɪmpl/", "adj", "简单的", "The app has a simple and clear design.", "A2", "tech"),
    ("invite", "/ɪnˈvaɪt/", "v", "邀请", "They invited us to dinner on Saturday.", "A2", "social"),
    ("repair", "/rɪˈpeə/", "v", "修理", "I need to repair my laptop before the meeting.", "A2", "tech"),
    ("subway", "/ˈsʌbweɪ/", "n", "地铁", "Taking the subway is faster than driving.", "A2", "travel"),
    ("deadline", "/ˈdedlaɪn/", "n", "截止日期", "The deadline for the application is Friday.", "B1", "work"),
    ("refund", "/ˈriːfʌnd/", "n", "退款", "I asked for a refund because the item was broken.", "B1", "social"),
    ("postpone", "/pəˈspəʊn/", "v", "推迟", "They decided to postpone the meeting until Monday.", "B1", "work"),
    ("convenient", "/kənˈviːniənt/", "adj", "方便的", "The hotel is in a convenient location.", "B1", "travel"),
    ("recommend", "/ˌrekəˈmend/", "v", "推荐", "Could you recommend a good restaurant nearby?", "B1", "food"),
    ("negotiate", "/nɪˈɡəʊʃieɪt/", "v", "谈判", "We need to negotiate the price with the supplier.", "B1", "work"),
    ("budget", "/ˈbʌdʒɪt/", "n", "预算", "The project went over budget last month.", "B1", "work"),
    ("symptom", "/ˈsɪmptəm/", "n", "症状", "A cough is a common symptom of a cold.", "B1", "health"),
    ("prescription", "/prɪˈskrɪpʃn/", "n", "处方", "You need a prescription for this medicine.", "B1", "health"),
    ("commute", "/kəˈmjuːt/", "n", "通勤", "My commute takes forty minutes each way.", "B1", "work"),
    ("environment", "/ɪnˈvaɪrənmənt/", "n", "环境", "We should protect the environment for future generations.", "B1", "study"),
    ("purpose", "/ˈpɜːpəs/", "n", "目的", "What is the purpose of this visit?", "B1", "travel"),
    ("achieve", "/əˈtʃiːv/", "v", "实现；达到", "She worked hard to achieve her goals.", "B1", "study"),
    ("available", "/əˈveɪləbl/", "adj", "有空的；可获得的", "Are you available for a call tomorrow morning?", "B1", "work"),
    ("reduce", "/rɪˈdjuːs/", "v", "减少", "Walking to work can reduce stress.", "B1", "health"),
    ("opportunity", "/ˌɒpəˈtjuːnəti/", "n", "机会", "This job is a great opportunity to learn.", "B1", "work"),
    ("advantage", "/ədˈvɑːntɪdʒ/", "n", "优势", "One advantage of the app is that it adapts to your level.", "B1", "tech"),
    ("crowded", "/ˈkraʊdɪd/", "adj", "拥挤的", "The subway is always crowded at eight.", "B1", "travel"),
    ("flexible", "/ˈfleksəbl/", "adj", "灵活的", "Our schedule is flexible, so let me know what works.", "B1", "work"),
    ("grateful", "/ˈɡreɪtfl/", "adj", "感激的", "I'm grateful for your help with the project.", "B1", "social"),
    ("accomplish", "/əˈkʌmplɪʃ/", "v", "完成；实现", "We accomplished more than expected this week.", "B2", "work"),
    ("ambiguous", "/æmˈbɪɡjuəs/", "adj", "含糊的", "The instructions were ambiguous, so we asked for clarification.", "B2", "work"),
    ("anticipate", "/ænˈtɪsɪpeɪt/", "v", "预料", "We didn't anticipate such a high demand.", "B2", "work"),
    ("coherent", "/kəʊˈhɪərənt/", "adj", "连贯的", "She gave a clear and coherent explanation.", "B2", "study"),
    ("compromise", "/ˈkɒmprəmaɪz/", "n", "妥协", "After hours of discussion, they reached a compromise.", "B2", "social"),
    ("controversial", "/ˌkɒntrəˈvɜːʃl/", "adj", "有争议的", "The new policy is controversial among employees.", "B2", "work"),
    ("deteriorate", "/dɪˈtɪəriəreɪt/", "v", "恶化", "His health deteriorated after he stopped exercising.", "B2", "health"),
    ("discrepancy", "/dɪˈskrepənsi/", "n", "差异；不一致", "There is a discrepancy between the report and the receipts.", "B2", "work"),
    ("emphasize", "/ˈemfəsaɪz/", "v", "强调", "The manager emphasized the importance of clear communication.", "B2", "work"),
    ("feasible", "/ˈfiːzəbl/", "adj", "可行的", "Is it feasible to finish the whole project by Friday?", "B2", "work"),
    ("incentive", "/ɪnˈsentɪv/", "n", "激励；奖励", "The company offers a bonus as an incentive.", "B2", "work"),
    ("inevitable", "/ɪnˈevɪtəbl/", "adj", "不可避免的", "Some delays are inevitable with a large team.", "B2", "work"),
    ("justify", "/ˈdʒʌstɪfaɪ/", "v", "证明…合理", "How do you justify the extra cost?", "B2", "work"),
    ("mitigate", "/ˈmɪtɪɡeɪt/", "v", "减轻", "Regular exercise can mitigate the effects of stress.", "B2", "health"),
    ("perceive", "/pəˈsiːv/", "v", "察觉；认为", "Customers perceive the brand as reliable.", "B2", "social"),
    ("resilient", "/rɪˈzɪliənt/", "adj", "有韧性的", "Small businesses proved remarkably resilient during the crisis.", "B2", "work"),
    ("substantial", "/səbˈstænʃl/", "adj", "大量的；实质性的", "The team made substantial progress this month.", "B2", "work"),
    ("versatile", "/ˈvɜːsətaɪl/", "adj", "多才多艺的；通用的", "She is a versatile designer who can work on many styles.", "B2", "work"),
    ("meticulous", "/məˈtɪkjələs/", "adj", "一丝不苟的", "The accountant is meticulous about every detail.", "C1", "work"),
    ("pragmatic", "/præɡˈmætɪk/", "adj", "务实的", "We need a pragmatic solution, not a perfect one.", "C1", "work"),
    ("ubiquitous", "/juːˈbɪkwɪtəs/", "adj", "无处不在的", "Smartphones have become ubiquitous in daily life.", "C1", "tech"),
    ("arbitrary", "/ˈɑːbɪtrəri/", "adj", "任意的；武断的", "The decision seemed arbitrary and unfair.", "C1", "work"),
    ("plausible", "/ˈplɔːzəbl/", "adj", "似乎合理的", "He offered a plausible explanation for the delay.", "C1", "study"),
    ("scrutinize", "/ˈskruːtənaɪz/", "v", "仔细审查", "Investors scrutinize every line of the financial report.", "C1", "work"),
    ("alleviate", "/əˈliːvieɪt/", "v", "缓解", "The new policy aims to alleviate traffic congestion.", "C1", "social"),
    ("comprehensive", "/ˌkɒmprɪˈhensɪv/", "adj", "全面的", "The guide offers a comprehensive introduction to the topic.", "C1", "study"),
    ("detrimental", "/ˌdetrɪˈmentl/", "adj", "有害的", "Lack of sleep is detrimental to your health.", "C1", "health"),
    ("futile", "/ˈfjuːtaɪl/", "adj", "徒劳的", "It is futile to argue with him about the schedule.", "C1", "social"),
    ("indispensable", "/ˌɪndɪˈspensəbl/", "adj", "不可或缺的", "A good dictionary is indispensable for advanced learners.", "C1", "study"),
    ("obsolete", "/ˈɒbsəliːt/", "adj", "过时的", "Many of these skills will be obsolete in ten years.", "C1", "tech"),
]

WORDS = [
    {"id": "w_" + w, "word": w, "phonetic": ph, "pos": pos, "zh": zh, "example": ex, "cefr": cefr, "topic": topic}
    for (w, ph, pos, zh, ex, cefr, topic) in _W
]

# (skill_key, cefr, question, [options], answer_index, explain)
_G = [
    ("grammar.past_tense", "A2", "I ___ to the gym yesterday evening.", ["went", "go", "have gone", "going"], 0, "yesterday evening 是明确过去时间，用一般过去时 went。"),
    ("grammar.past_tense", "B1", "When I arrived at the station, the train ___.", ["had already left", "has already left", "already leaves", "was already leave"], 0, "过去某动作之前已完成，用过去完成时 had left。"),
    ("grammar.articles", "A2", "She bought ___ umbrella yesterday.", ["an", "a", "the", "不填"], 0, "umbrella 以元音音素开头，用 an。"),
    ("grammar.articles", "B1", "___ information you gave me was really useful.", ["The", "An", "A", "不填"], 0, "特指对方给的信息，用 The；information 不可数，不加 a/an。"),
    ("grammar.prepositions_time", "A2", "We'll meet ___ Friday afternoon.", ["on", "in", "at", "to"], 0, "具体某天的上午/下午用 on。"),
    ("grammar.prepositions_time", "B1", "I've been waiting for the bus ___ twenty minutes.", ["for", "since", "in", "from"], 0, "for + 时间段；since + 时间点。"),
    ("grammar.comparatives", "A2", "This solution is ___ efficient than the old one.", ["more", "most", "much", "as"], 0, "多音节形容词比较级用 more + 原级，后有 than。"),
    ("grammar.comparatives", "B1", "It's the ___ film I've ever seen.", ["best", "better", "good", "well"], 0, "the + 最高级 + I've ever seen，表示“我看过最…的”。"),
    ("grammar.present_perfect", "A2", "I ___ my homework already.", ["have finished", "finished", "am finishing", "finish"], 0, "already 常与现在完成时连用，强调对现在的影响。"),
    ("grammar.present_perfect", "B1", "He ___ in Shanghai since 2019.", ["has lived", "lives", "lived", "is living"], 0, "since + 时间点，用现在完成时表示持续到现在。"),
    ("grammar.conditionals", "B1", "If it ___ tomorrow, we'll cancel the picnic.", ["rains", "will rain", "rained", "is raining"], 0, "主将从现：主句 will，条件状语从句用一般现在时。"),
    ("grammar.conditionals", "B2", "If I ___ more time, I would learn another language.", ["had", "have", "will have", "would have"], 0, "与现在事实相反的虚拟语气，从句用过去式 had。"),
    ("grammar.passive_voice", "B1", "The report ___ by the team last week.", ["was written", "wrote", "has written", "was write"], 0, "主语 report 是动作承受者且为过去时间，用一般过去时被动 was written。"),
    ("grammar.passive_voice", "B2", "The new bridge ___ next year.", ["will be built", "will build", "builds", "is building"], 0, "桥是被建造的，且时间在未来，用一般将来时被动。"),
    ("grammar.subject_verb_agreement", "B1", "Each of the students ___ a different topic.", ["has", "have", "are", "having"], 0, "Each of + 复数名词，谓语与 Each 一致，用单数 has。"),
    ("grammar.subject_verb_agreement", "B2", "The number of applicants ___ increasing every year.", ["is", "are", "were", "have been"], 0, "the number of... 表示数量，谓语用单数 is。"),
    ("grammar.infinitive_gerund", "A2", "I'm looking forward to ___ you again.", ["seeing", "see", "saw", "seen"], 0, "look forward to 中 to 是介词，后接动名词 seeing。"),
    ("grammar.infinitive_gerund", "B1", "She suggested ___ a new restaurant for the party.", ["trying", "to try", "try", "tried"], 0, "suggest 后接动名词，不接不定式。"),
    ("grammar.modals", "B1", "You ___ wear a helmet in this area—it's the law.", ["must", "mustn't", "can't", "might"], 0, "法律要求用 must 表示必须。"),
    ("grammar.modals", "B2", "I'm not sure, but he ___ be at home.", ["might", "must", "should", "will"], 0, "I'm not sure 表示把握不大，用 might。"),
]

GRAMMAR = [
    {
        "id": f"g_{skill.split('.')[1]}_{i % 2 + 1}",
        "skill_key": skill,
        "cefr": cefr,
        "q": q,
        "options": opts,
        "answer": idx,
        "explain": explain,
    }
    for i, (skill, cefr, q, opts, idx, explain) in enumerate(_G)
]

# 对话：body 存台词与题干（不含答案），answer.quiz 存每题正确选项下标与解析
DIALOGUES = [
    {
        "id": "d_hotel", "cefr": "A2", "topic": "travel", "title": "At the hotel front desk", "scene": "酒店前台办理入住",
        "lines": [
            ("A", "Good evening. I have a reservation under the name Li."),
            ("B", "Welcome. Could I see your passport, please?"),
            ("A", "Sure, here it is. I booked a double room for three nights."),
            ("B", "Thank you. You're in room 508. Breakfast is from seven to ten."),
            ("A", "Great. Is there Wi-Fi in the room?"),
            ("B", "Yes, it's free. The password is on your key card."),
        ],
        "quiz": [
            {"q": "Where does this conversation take place?", "options": ["At a hotel reception", "At an airport gate", "In a restaurant", "At a train station"], "index": 0, "explain": "对话里出现了 reservation、room、key card，说明是酒店前台。"},
            {"q": "How many nights will the guest stay?", "options": ["Three nights", "Two nights", "Five nights", "One night"], "index": 0, "explain": "客人在第三句说 booked a double room for three nights。"},
        ],
    },
    {
        "id": "d_clinic", "cefr": "A2", "topic": "health", "title": "At the clinic", "scene": "诊所看诊",
        "lines": [
            ("A", "What seems to be the problem?"),
            ("B", "I've had a sore throat and a headache since Monday."),
            ("A", "Do you have a fever?"),
            ("B", "I checked this morning. It was thirty-eight degrees."),
            ("A", "You probably have a common cold. Take this medicine twice a day and rest."),
            ("B", "Should I stay home from work?"),
            ("A", "Yes, for two days at least."),
        ],
        "quiz": [
            {"q": "What is the conversation mainly about?", "options": ["The patient's symptoms and treatment", "A job interview at a hospital", "How to book a dentist appointment", "A trip to see a friend"], "index": 0, "explain": "医生在问症状并给出用药建议。"},
            {"q": "How often should the patient take the medicine?", "options": ["Twice a day", "Once a day", "Three times a day", "Every two hours"], "index": 0, "explain": "医生说 Take this medicine twice a day。"},
        ],
    },
    {
        "id": "d_interview", "cefr": "B1", "topic": "work", "title": "A job interview", "scene": "求职面试",
        "lines": [
            ("A", "Thanks for coming in, Maria. Your CV mentions a year in Dublin."),
            ("B", "That's right. I worked there as a marketing assistant after university."),
            ("A", "What did you learn from that experience?"),
            ("B", "I learned to write clearly and to work with clients under pressure."),
            ("A", "That's important. Our team deals with clients every day. Why do you want this role?"),
            ("B", "I want to grow in a bigger team, and I'm interested in your new products."),
            ("A", "Great. We'll call you before Friday."),
        ],
        "quiz": [
            {"q": "What experience did the candidate mention?", "options": ["Working as a marketing assistant", "Leading a sales team", "Teaching English abroad", "Managing a hotel"], "index": 0, "explain": "第二句说 worked there as a marketing assistant。"},
            {"q": "When will the company contact her?", "options": ["Before Friday", "Before Monday", "Tomorrow morning", "Next month"], "index": 0, "explain": "最后一句 We'll call you before Friday。"},
        ],
    },
    {
        "id": "d_project", "cefr": "B1", "topic": "work", "title": "Checking a project timeline", "scene": "项目进度沟通",
        "lines": [
            ("A", "Before we finish, let's check the timeline for the new project."),
            ("B", "The design should be ready by Wednesday, but we may need two more days."),
            ("A", "That's a problem. The client presentation is next Monday."),
            ("B", "I understand. I can finish the main pages by Thursday if we drop the extra animations."),
            ("A", "OK, do that. Who will test it?"),
            ("B", "Tom will test it on Friday morning."),
        ],
        "quiz": [
            {"q": "Why is the first speaker worried?", "options": ["The design may miss the client presentation", "The budget has been cut", "Tom is leaving the team", "The client cancelled the project"], "index": 0, "explain": "设计可能推迟两天，而客户演示在下周一。"},
            {"q": "What will the team drop to save time?", "options": ["The extra animations", "The main pages", "The Friday test", "The client presentation"], "index": 0, "explain": "第四句 if we drop the extra animations。"},
        ],
    },
    {
        "id": "d_restaurant", "cefr": "B1", "topic": "food", "title": "Ordering at a restaurant", "scene": "餐厅点餐",
        "lines": [
            ("A", "Good evening. Do you have a table for two?"),
            ("B", "Yes, by the window. Are you ready to order?"),
            ("A", "I'd like the grilled fish, and a green salad on the side."),
            ("B", "Would you like anything to drink?"),
            ("A", "Just sparkling water, please. Could we have the bill at the same time? We're in a hurry."),
            ("B", "Of course. It'll be about fifteen minutes."),
        ],
        "quiz": [
            {"q": "Where are they?", "options": ["In a restaurant", "In a supermarket", "At a train station", "At a hotel reception"], "index": 0, "explain": "点餐、table、bill 都指向餐厅。"},
            {"q": "Why does the customer ask for the bill early?", "options": ["They are in a hurry", "They did not like the food", "They forgot their wallet", "They are waiting for friends"], "index": 0, "explain": "顾客说 We're in a hurry。"},
        ],
    },
    {
        "id": "d_course", "cefr": "B2", "topic": "study", "title": "Choosing a course this term", "scene": "讨论选课",
        "lines": [
            ("A", "Have you decided which online course to take this term?"),
            ("B", "I'm torn between data analytics and public speaking. The first looks better for my CV, but the second would help me at work right away."),
            ("A", "Can't you do both? The analytics course is recorded, isn't it?"),
            ("B", "Yes, but the speaking course has live sessions twice a week, and I don't want to overload myself."),
            ("A", "Why not start with speaking this term and take analytics next term?"),
            ("B", "That makes sense. The speaking deadline is earlier anyway."),
        ],
        "quiz": [
            {"q": "What are the speakers mainly discussing?", "options": ["Which course to take this term", "How to write a better CV", "How to run a live session", "Whether to change jobs"], "index": 0, "explain": "开头就在问 which online course to take。"},
            {"q": "Why is the second speaker worried about taking both courses?", "options": ["The speaking course has live sessions and could be too much", "The analytics course is too expensive", "The courses start on the same day", "The deadline has already passed"], "index": 0, "explain": "live sessions twice a week，担心 overload。"},
        ],
    },
]

DIALOGUE_QUIZ_SKILLS = ["listen.gist", "listen.detail"]

SENTENCES = [
    {"id": "s_book_table", "cefr": "A2", "text": "I'd like to book a table for two, please.", "zh": "我想订一张两人桌。", "tags": ["pron.linking", "pron.rhythm"]},
    {"id": "s_waiting", "cefr": "A2", "text": "Thank you for waiting. The doctor will see you now.", "zh": "感谢等候，医生现在可以看您了。", "tags": ["pron.th", "pron.rhythm"]},
    {"id": "s_station", "cefr": "A2", "text": "Could you tell me where the nearest station is?", "zh": "能告诉我最近的车站在哪吗？", "tags": ["pron.intonation", "pron.linking"]},
    {"id": "s_three_months", "cefr": "B1", "text": "I've been working on this project for three months.", "zh": "这个项目我已经做了三个月了。", "tags": ["pron.rhythm", "pron.linking"]},
    {"id": "s_best_decision", "cefr": "B1", "text": "It's the best decision I've ever made.", "zh": "这是我做过的最好的决定。", "tags": ["pron.linking", "pron.stress"]},
    {"id": "s_new_policy", "cefr": "B1", "text": "She thinks that the new policy will help everyone.", "zh": "她认为新政策会帮助到每一个人。", "tags": ["pron.th", "pron.stress"]},
    {"id": "s_more_time", "cefr": "B1", "text": "If I had more time, I would travel around the country.", "zh": "如果我有更多时间，我会环游全国。", "tags": ["pron.intonation", "pron.linking"]},
    {"id": "s_meeting_moved", "cefr": "B1", "text": "The meeting has been moved to Thursday afternoon.", "zh": "会议改到了周四下午。", "tags": ["pron.stress", "pron.rhythm"]},
    {"id": "s_three_things", "cefr": "B1", "text": "There are three things we need to discuss today.", "zh": "今天有三件事需要讨论。", "tags": ["pron.th", "pron.rhythm"]},
    {"id": "s_although", "cefr": "B2", "text": "Although the results were disappointing, the team remained optimistic.", "zh": "尽管结果令人失望，团队仍然保持乐观。", "tags": ["pron.rhythm", "pron.stress"]},
    {"id": "s_report", "cefr": "B2", "text": "The report, which was published last week, attracted a lot of attention.", "zh": "上周发布的那份报告引起了广泛关注。", "tags": ["pron.intonation", "pron.rhythm"]},
    {"id": "s_anticipated", "cefr": "B2", "text": "We should have anticipated the problem before it happened.", "zh": "在问题发生之前，我们本该预料到的。", "tags": ["pron.linking", "pron.stress"]},
    {"id": "s_regulations", "cefr": "C1", "text": "The new regulations will inevitably have a significant impact on small businesses.", "zh": "新规将不可避免地对小企业产生重大影响。", "tags": ["pron.stress", "pron.rhythm"]},
    {"id": "s_matters_most", "cefr": "C1", "text": "What matters most is not the answer, but the reasoning behind it.", "zh": "最重要的不是答案，而是答案背后的推理。", "tags": ["pron.rhythm", "pron.intonation"]},
    {"id": "s_criticism", "cefr": "C1", "text": "Despite the criticism, she remained convinced that her approach was right.", "zh": "尽管受到批评，她仍坚信自己的方法是对的。", "tags": ["pron.linking", "pron.rhythm"]},
]

OPEN_PROMPT = {
    "prompt": "Describe a recent trip or a place you would like to visit. Why does it interest you?",
    "zh": "描述一次最近的旅行，或一个你想去的地方，并说明它为什么吸引你。",
    "min_words": 30,
    "max_words": 120,
}

TOPIC_ZH = {
    "travel": "旅行出行", "work": "职场沟通", "daily": "日常生活", "food": "餐饮点单",
    "study": "学习校园", "tech": "科技数码", "health": "健康就医", "social": "社交来往",
}


def _word_row(w):
    return {
        "id": w["id"], "type": "word", "title": w["word"], "cefr": w["cefr"], "topic": w["topic"],
        "tags": repo.jd(["word", w["pos"]]),
        "body": repo.jd({k: w[k] for k in ("word", "phonetic", "pos", "zh", "example")}),
        "answer": repo.jd({"word": w["word"], "zh": w["zh"]}),
    }


def _grammar_row(g):
    return {
        "id": g["id"], "type": "quiz", "title": g["skill_key"], "cefr": g["cefr"], "topic": "grammar",
        "tags": repo.jd([g["skill_key"]]),
        "body": repo.jd({"q": g["q"], "options": g["options"]}),
        "answer": repo.jd({"index": g["answer"], "explain": g["explain"]}),
    }


def _dialogue_row(d):
    return {
        "id": d["id"], "type": "dialogue", "title": d["title"], "cefr": d["cefr"], "topic": d["topic"],
        "tags": repo.jd(["dialogue"]),
        "body": repo.jd({
            "title": d["title"], "scene": d["scene"],
            "lines": [{"speaker": s, "text": t} for s, t in d["lines"]],
            "quiz": [{"q": q["q"], "options": q["options"], "skill": DIALOGUE_QUIZ_SKILLS[i]}
                     for i, q in enumerate(d["quiz"])],
        }),
        "answer": repo.jd({"quiz": [{"index": q["index"], "explain": q["explain"]} for q in d["quiz"]]}),
    }


def _sentence_row(s):
    return {
        "id": s["id"], "type": "sentence", "title": s["text"][:40], "cefr": s["cefr"], "topic": "pron",
        "tags": repo.jd(s["tags"]),
        "body": repo.jd({"text": s["text"], "zh": s["zh"]}),
        "answer": None,
    }


def seed(conn):
    """幂等写入种子内容：已存在则更新正文，不覆盖用户数据。"""
    rows = ([_word_row(w) for w in WORDS] + [_grammar_row(g) for g in GRAMMAR]
            + [_dialogue_row(d) for d in DIALOGUES] + [_sentence_row(s) for s in SENTENCES])
    ts = repo.now_iso()
    for r in rows:
        conn.execute(
            """INSERT INTO content_items (id, type, title, cefr, topic, tags, body, answer, audio, source, license, attribution, is_active, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)
               ON CONFLICT(id) DO UPDATE SET
                 title=excluded.title, cefr=excluded.cefr, topic=excluded.topic, tags=excluded.tags,
                 body=excluded.body, answer=excluded.answer, is_active=1""",
            (r["id"], r["type"], r["title"], r["cefr"], r["topic"], r["tags"], r["body"], r["answer"],
             None, "pace_seed", "CC BY 4.0", "Pace 示例内容（自写）", ts),
        )
    conn.commit()
    return len(rows)
