"""An example: six pictures for the three sentences in channels/xname/spoken/ID.txt. Read the text at the top of quick.py for everything else.
  1  In our kitchen, the toaster answers back.
  2  This morning I asked for two slices. It said no!
  3  So I said please. And then it gave me three."""
from quick import *
CK = None
thing("chatty", "box 1.7,.9,1.2 0,0,.6 #d9525c~ .2; box 1.2,.5,.08 0,0,1.2 #22252e .02; ball .17 -.36,-.44,.78 #fffaf0; ball .17 .36,-.44,.78 #fffaf0; ball .09 -.34,-.58,.78 #22252e; ball .09 .34,-.58,.78 #22252e; box .62,.08,.1 0,-.46,.4 #22252e .03; box .14,.3,.3 .92,0,.8 #22252e .05")
thing("toasty", "box .9,.16,.9 0,0,.45 #d99a4e .16; box .7,.2,.7 0,0,.45 #fbe3b4 .1")
q(1, "", "K day", "hero -1.5 3.8 20 idle shock", "table .9 3.0 0; chatty .75 2.7 2.5 0 .95", "wide x+1.2")
q(1, "answers", "K day", "", "table 0 3.0 0; chatty 0 2.7 2.5 0 1.25 ~shake", "z-.4")
q(2, "", "K day", "hero -1.4 3.8 20 point plain", "table .9 3.0 0; chatty .75 2.7 2.5 0 .95", "wide low x+1.2")
q(2, "it", "K day", "hero -1.5 3.8 20 idle shock", "table .9 3.0 0; chatty .75 2.7 2.5 0 1.15 ~shake; txt:NO .7 2.4 4.9 .7 @no", "wide x+1.2")
q(3, "", "K day", "hero -1.4 3.8 20 clasp gentle", "table .9 3.0 0; chatty .75 2.7 2.5 0 .95", "wide x+1.2")
q(3, "three", "K day", "hero -1.5 3.8 20 cheer laugh", "table .9 3.0 0; chatty .75 2.7 2.5 0 .95; toasty -.1 2.6 4.2 0 .8; toasty%2 .75 2.6 4.8 0 .8; toasty%3 1.6 2.6 4.2 0 .8", "wide high x+1.2")
finish("xexample-001", "playful 1", "boing 2.no, ding 3.three")
