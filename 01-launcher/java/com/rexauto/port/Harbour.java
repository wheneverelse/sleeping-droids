package com.rexauto.port;

import android.app.Activity;
import android.graphics.Typeface;
import android.graphics.drawable.*;
import android.view.*;
import android.widget.*;

final class Harbour {
    static final int PAPER=0xfffff3dc, AMBER=0xffffb865, MIST=0xffbecfce, SEA=0xff80e1cc, INK=0xff071a22;
    final Activity app;
    final float unit;
    Harbour(Activity a) {
        app=a;
        android.util.DisplayMetrics m=a.getResources().getDisplayMetrics();
        unit=Math.min(m.widthPixels/850f,m.heightPixels/512f);
    }
    int u(int n){return Math.round(n*unit);}
    LinearLayout stack(boolean vertical) {
        LinearLayout l=new LinearLayout(app);
        l.setOrientation(vertical?1:0);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    TextView type(String s,int size,int color,boolean bold) {
        TextView t=new TextView(app);
        t.setText(s);
        t.setTextSize(0,u(size));
        t.setTextColor(color);
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",0));
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setIncludeFontPadding(false);
        return t;
    }
    GradientDrawable tile(int fill,int stroke) {
        GradientDrawable d=new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(u(6));
        d.setStroke(u(1),stroke);
        return d;
    }
    TextView action(String label,boolean primary,Runnable run) {
        TextView t=type(label,17,primary?INK:PAPER,true);
        t.setGravity(Gravity.CENTER);
        t.setFocusable(true);
        t.setOnClickListener(v->run.run());
        StateListDrawable d=new StateListDrawable();
        d.addState(new int[]{android.R.attr.state_pressed},tile(primary?SEA:0xff245059,SEA));
        d.addState(new int[]{android.R.attr.state_focused},tile(primary?AMBER:0xff21454a,PAPER));
        d.addState(new int[]{},tile(primary?AMBER:0xbf102730,primary?AMBER:0x446cb6bc));
        t.setBackground(d);
        return t;
    }
    void gap(LinearLayout p,int n){p.addView(new Space(app),u(n),u(n));}
    void grow(LinearLayout p){p.addView(new Space(app),new LinearLayout.LayoutParams(0,0,1));}
}
