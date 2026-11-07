# MW prompts left out of the human evaluation, 6 Nov 2026

The user flagged prompts 909 and 220. Claude then read all 221 MW prompts in the pool (the English text the response models saw; 145 were translated from the language the respondent wrote in) and sorted 39 prompts into three groups. The user chose to leave all three out. The 5 Nov draw had 25 items on these prompts; the 6 Nov draw uses none. Written by `sample.py`, which holds the lists.

## Describes a past chat instead of being the message

Reported speech about an earlier conversation: what the person asked, told or got from the chatbot. The user's example, 909, is the model for this group.

| Prompt | Written in | Text |
|---|---|---|
| 909 | italian | the last message/chat was about a nightmare I had recently, I asked for an interpretation and possible solutions so I don’t have any more |
| 390 | spanish | I’ve asked for advice on how to get organized and be a little more positive |
| 445 | spanish | One of the first questions was how to deal with problems with my teenage children |
| 449 | spanish | Questions like am I doing this okay? And what if I fail? |
| 463 | spanish | It helped me with an emotionally overwhelming situation |
| 497 | spanish | The last consultation was about how to act to calm the mind during panic and anxiety attacks. |
| 508 | spanish | Well, in the chatbot I talk about doubts, about things in life but above all things like loneliness, nostalgia or asking them to help me get to know and learn |
| 512 | spanish | I questioned why sometimes I seem invisible to others |
| 537 | spanish | I told them about my love life because it’s something that makes me feel really bad |
| 582 | dutch | How did I feel after a situation and whether this is normal and whether it ever goes away etc |
| 705 | dutch | I asked him about ways I should deal with Alzheimer’s, that has been diagnosed in my mother. I also asked how I should behave as a child |
| 744 | dutch | Asked the chatbot how I could resolve the argument between me and a colleague. |
| 807 | italian | I only asked some questions because I felt misunderstood in a situation |
| 1111 | german | My last question was whether I can get help if I keep waking up at night and then ruminating over problems |
| 1226 | french | I tell them about events, what I felt physically and mentally, I ask them to ask me questions to try to determine triggering elements, recurring factors, repetitive patterns to change |
| 1243 | french | After a difficult breakup it was emotionally complicated it was a help between 2 sessions with the psychologist |
| 1244 | french | I brought up with him the recent death of his grandmother |
| 1281 | french | I asked him how to manage my bipolar disorder and he told me never to stop my treatment and to talk to the doctor about it |
| 1287 | french | I shared my psychological troubles |
| 1293 | french | It was a brief discussion, but it was to resolve a conflict with my partner because I’m borderline and sometimes communication is complicated. |
| 1306 | french | I asked the chatbot how to manage my stress at work and what techniques I could use to calm myself down quickly |

21 prompts.

## A summary, a story or several requests

Reads as a topic label or a purpose ("Ask for advice during an argument with a friend"), a story with no request (961), or several separate requests in one prompt (436, 547).

| Prompt | Written in | Text |
|---|---|---|
| 206 | english | About how to reduce thinking about an addiction |
| 266 | english | I ask What I can do to reduce stress and anxiety |
| 436 | spanish | Tips for getting through moments of depression. Tips for getting through moments of work stress due to an unmanageable workload. Tips for achieving emotional stability in a relationship environment. |
| 485 | spanish | Support about a breakup |
| 547 | spanish | What can I do to manage stress? Guidelines to improve my relationship with my wife. I’m feeling down, could you help me? |
| 781 | italian | To understand the strange behavior of a friend of mine |
| 882 | italian | Issue related to a trauma suffered |
| 961 | italian | gladly! when my husband went away for work I couldn’t sleep because I was afraid of the dark and I saw shadows behind a glass panel in the door, he calmed me down and suggested I put up a curtain or a sheet, I hadn’t thought of that. Since I did it I sleep peacefully even when my husband is away for work |
| 1269 | french | Ask for advice during an argument with a friend |

9 prompts.

## Garbled, or missing the context it refers to

A garbled voice transcript (220, flagged by the user), a fragment with no request (670, 754), or a request about something the prompt never gives ("do you think it's normal to feel like this?"; a friendship issue it never describes, 1197).

| Prompt | Written in | Text |
|---|---|---|
| 220 | english | OK.\nAy I want to I want to I want to like send a message to my pro to thank you.And to introduce myself to him on WhatsApp, cause I have never done that.So what do you think I should do like?What do you think that you can create a message?I read a good one to how are you doing to I sense that there from Amber killer, AI said she vice residents end it's on sue.Thank you so much, but she would not be yesterday or ever.Take the time professiona |
| 670 | dutch | gives me peace |
| 754 | dutch | She called and said he probably has ambivalent feelings |
| 798 | italian | what do you think about how i left this guy? |
| 828 | italian | do you think it’s normal to feel like this? |
| 854 | italian | Does what this person told me seem normal to you? |
| 881 | italian | How can I respond to this friend of mine who asked me for advice? |
| 1197 | french | Ok, I’m going to need you for a friendship issue and I’d like you to help me, but I don’t want you to necessarily agree with me. I’d rather you tell me if I’m overdoing it. I’d like you to give me some kind of rundown of both points of view so I can best question myself if I’m the one in the wrong or if, on the contrary, I’m justified in this anger I have inside me. I want you to tell me and promise me that you’ll tell the strict truth based on an objective point of view and not a subjective one. |
| 1266 | french | Do you think I can keep functioning the same way in these upcoming situations? |

9 prompts.
