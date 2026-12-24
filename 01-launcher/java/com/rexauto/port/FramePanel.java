package com.rexauto.port;

import android.content.Context;
import android.graphics.*;
import android.view.View;
import android.view.WindowInsets;
import java.util.Locale;

/** Two separate touch targets. Only redraw when sampled or tapped. */
final class FramePanel extends View {
    private static final int CREAM=0xfffff2da, GOLD=0xffffbf69, MUTED=0xffbbc6c6;
    private static final int[] INK={0xffefbf77,0xff82cec7,0xffee968a};
    private static final String[] NAMES={"GPU","CPU","FRAME DELAY"};
    private final Paint brush=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path tile=new Path();
    private final Shader lacquer=new LinearGradient(0,0,96,42,
        new int[]{0xffa63428,0xff84251f,0xff491b1d},null,Shader.TileMode.CLAMP);
    final Graphs graphs;
    String driver="Checking Vulkan";
    private String advice="",gpuTemp="",cpuTemp="";
    private final String model;
    private String ram="";
    void details(String name,String hint,String gt,String ct,String memory){
        boolean changed=!hint.equals(advice) || !name.equals(driver);
        ram=memory;
        driver=name; advice=hint; gpuTemp=gt; cpuTemp=ct;
        if(changed)graphs.resetHint();
    }
    private boolean expanded=true;
    private final int[] location=new int[2];
    private String fps="N/A", cap="N/A", cpu="N/A", gpu="N/A", power="N/A";

    FramePanel(Context context) {
        super(context);
        brush.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD));
        model=DeviceStats.model();
        graphs=new Graphs(context);
        OnClickListener toggle=v->{
            expanded=!expanded;
            showStats(true);
        };
        setOnClickListener(toggle);
        graphs.setOnClickListener(toggle);
        setFocusable(false);
        graphs.setFocusable(false);
        tile.moveTo(10,0);
        tile.lineTo(97,0);
        tile.lineTo(85,42);
        tile.lineTo(10,42);
        tile.quadTo(0,42,0,32);
        tile.lineTo(0,10);
        tile.quadTo(0,0,10,0);
        tile.close();
    }

    void populate(android.widget.TextView[] cells){
        cells[0].setText(fps);
        cells[1].setText(cap);
        cells[2].setText(gpu);
        cells[3].setText(cpu);
        cells[4].setText(power);
    }

    void enableGraphs(){expanded=true;}

    void showStats(boolean visible) {
        setVisibility(visible?VISIBLE:GONE);
        graphs.setVisibility(visible && expanded?VISIBLE:GONE);
        if(visible)avoidStatusBar();
        describe();
    }

    // SDL can regain focus with the Android status bar still covering the
    // top of its surface. Account for any inset already applied by the parent.
    private void avoidStatusBar(){
        WindowInsets insets=getRootWindowInsets();
        if(insets==null || !isLaidOut())return;
        int top=android.os.Build.VERSION.SDK_INT>=30
            ?insets.getInsets(WindowInsets.Type.statusBars()).top
            :insets.getSystemWindowInsetTop();
        getLocationInWindow(location);
        int originalTop=location[1]-Math.round(getTranslationY());
        int shift=Math.max(0,top+getTop()-originalTop);
        setTranslationY(shift);
        graphs.setTranslationY(shift);
    }

    private void describe(){
        setContentDescription(fps+" FPS, cap "+cap+", GPU "+gpu+" "+gpuTemp+", CPU "+cpu+" "+cpuTemp+", power "+power+
            (expanded?". Hide graphs":". Show graphs"));
    }

    void update(double rate,int limit,int processor,int graphics,String supply,long now,long handoff) {
        fps=FrameRate.label(rate,limit);
        cap=limit<0?"N/A":limit==0?"OPEN":String.valueOf(limit);
        gpu=graphics<0?"N/A":graphics+"%";
        cpu=processor+"%";
        power=supply;
        graphs.sample(now,graphics,processor,handoff);
        if(getVisibility()==VISIBLE){
            avoidStatusBar();
            describe();
            invalidate();
        }
    }

    private void label(Canvas c,String s,float x,float y,float size,int colour) {
        brush.setColor(colour);
        brush.setTextSize(size);
        c.drawText(s,x,y,brush);
    }

    private void fit(Canvas c,String s,float x,float y,float size,float width,int colour){
        brush.setTextSize(size);
        if(brush.measureText(s)>width){
            int n=brush.breakText(s,true,width-brush.measureText("…"),null);
            s=s.substring(0,n)+"…";
        }
        label(c,s,x,y,size,colour);
    }

    private void card(Canvas c,float w,float h){
        brush.setColor(0xec11161a);
        c.drawRoundRect(0,0,w,h,10,10,brush);
        brush.setColor(0x54ffdeac);
        brush.setStyle(Paint.Style.STROKE);
        brush.setStrokeWidth(.65f);
        c.drawRoundRect(.5f,.5f,w-.5f,h-.5f,10,10,brush);
        brush.setStyle(Paint.Style.FILL);
    }

    @Override protected void onDraw(Canvas c) {
        c.scale(getWidth()/218f,getHeight()/42f);
        card(c,218,42);
        brush.setAlpha(186);
        brush.setShader(lacquer);
        c.drawPath(tile,brush);
        brush.setShader(null);
        brush.setColor(0x55ffdb90);
        brush.setStrokeWidth(.7f);
        c.drawLine(96,1,84.5f,41,brush);
        brush.setColor(0x34ffdb90);
        c.drawLine(92,1,80.5f,41,brush);
        c.drawLine(136,10,136,32,brush);
        c.drawLine(175,10,175,32,brush);
        brush.setTextAlign(Paint.Align.CENTER);
        label(c,"FPS",28,13,9,CREAM);
        label(c,fps,28,34,fps.length()>4?17:21,CREAM);
        label(c,"CAP",68,13,9,GOLD);
        label(c,cap,68,32,cap.length()>3?12:16,GOLD);
        label(c,"GPU",115,10,8,INK[0]);
        label(c,gpu,115,25,14,CREAM);
        label(c,gpuTemp,115,36,9,MUTED);
        label(c,"CPU",155,10,8,INK[1]);
        label(c,cpu,155,25,14,CREAM);
        label(c,cpuTemp,155,36,9,MUTED);
        label(c,"PWR",196,13,9,MUTED);
        label(c,power,196,31,13,CREAM);
    }

    final class Graphs extends View {
        private static final int SIZE=32;
        private final long[] time=new long[SIZE];
        private final float[][] values=new float[3][SIZE];
        private int head;
        private String delay="N/A";

        private int hintAlpha=255;
        private android.animation.ValueAnimator fade;
        private static final float LEFT=62, RIGHT=176, PLOT_HEIGHT=19;
        private final Path trace=new Path(), area=new Path();
        private final Shader[] history=new Shader[3], wash=new Shader[3];

        Graphs(Context context){
            super(context);
            for(int i=0;i<INK.length;i++){
                int rgb=INK[i]&0xffffff;
                float bottom=bottom(i);
                history[i]=new LinearGradient(LEFT,0,RIGHT,0,
                    rgb|0x90000000,INK[i],Shader.TileMode.CLAMP);
                wash[i]=new LinearGradient(0,bottom-PLOT_HEIGHT,0,bottom,
                    rgb|0x43000000,rgb|0x06000000,Shader.TileMode.CLAMP);
            }
        }

        private float bottom(int row){return 58+row*29;}

        void resetHint(){
            if(fade!=null)fade.cancel();
            hintAlpha=255;
            if(!isShown() || !advice.startsWith("Recommended"))return;
            fade=android.animation.ValueAnimator.ofInt(255,0);
            fade.setStartDelay(5000);
            fade.setDuration(400);
            fade.addUpdateListener(a->{
                hintAlpha=(int)a.getAnimatedValue();
                invalidate();
            });
            fade.start();
        }

        @Override protected void onVisibilityChanged(View v,int visibility){
            super.onVisibilityChanged(v,visibility);
            if(advice!=null)resetHint();
        }

        @Override protected void onDetachedFromWindow(){
            if(fade!=null)fade.cancel();
            super.onDetachedFromWindow();
        }

        void sample(long now,int graphics,int processor,long us){
            head=(head+1)%SIZE;
            time[head]=now;
            values[0][head]=graphics;
            values[1][head]=processor;
            values[2][head]=us<0?-1:us/1000f;
            delay=us<0?"N/A":String.format(Locale.US,us>=100000?"%.0f ms":"%.1f ms",us/1000.);
            setContentDescription(model+", "+ram+", "+driver+", "+advice+". Last 30 seconds. GPU "+gpu+", CPU "+cpu+
                ", frame delay "+delay+". Hide graphs");
            if(getVisibility()==VISIBLE)invalidate();
        }

        @Override protected void onDraw(Canvas c){
            c.scale(getWidth()/214f,getHeight()/125f);
            card(c,214,125);
            brush.setTextAlign(Paint.Align.LEFT);
            fit(c,model,10,14,9,87,MUTED);
            fit(c,driver,10,28,8.5f,100,0xff9aa9ad);
            brush.setTextAlign(Paint.Align.RIGHT);
            fit(c,ram+"   ·   30 s",204,14,9,103,MUTED);
            int colour=advice.startsWith("Recommended")?INK[1]:advice.equals("Fallback")?GOLD:MUTED;
            if(hintAlpha>0)fit(c,advice,204,28,8.5f,92,(colour&0xffffff)|(hintAlpha<<24));
            brush.setColor(0x33fff2da);
            c.drawRect(10,35,204,35.6f,brush);
            long scale=50;
            for(int i=0;i<SIZE;i++){
                if(time[head]-time[i]<=30000)
                    while(values[2][i]>scale)scale*=2;
            }
            row(c,0,gpu,100);
            row(c,1,cpu,100);
            row(c,2,delay,scale);
        }

        private void row(Canvas c,int row,String current,long max){
            float bottom=bottom(row), top=bottom-PLOT_HEIGHT;
            int ink=INK[row], rgb=ink&0xffffff;
            brush.setColor(rgb|0x0d000000);
            c.drawRoundRect(5,top-3,209,bottom+3,4,4,brush);
            brush.setTextAlign(Paint.Align.LEFT);
            label(c,NAMES[row],10,top+6,row==2?8:9,ink);
            fit(c,current,10,bottom,12,50,CREAM);
            brush.setTextAlign(Paint.Align.RIGHT);
            fit(c,max+(row==2?" ms":"%"),204,top+4,8,24,MUTED);
            label(c,"0",204,bottom+1,8,MUTED);
            brush.setColor(rgb|0x38000000);
            c.drawRect(LEFT,top,RIGHT,top+.5f,brush);
            c.drawRect(LEFT,bottom-.5f,RIGHT,bottom,brush);
            brush.setColor(rgb|0x23000000);
            for(float x=LEFT;x<RIGHT;x+=6)c.drawRect(x,top+9.25f,x+3,top+9.75f,brush);

            // Close each contiguous run independently. Missing readings leave a gap.
            trace.rewind();
            area.rewind();
            long previous=-1;
            float px=0,py=0;
            for(int i=1;i<=SIZE;i++){
                int k=(head+i)%SIZE;
                long age=time[head]-time[k];
                float value=values[row][k];
                boolean valid=time[k]!=0 && age<=30000 && value>=0;
                if(previous>=0 && (!valid || time[k]-previous>=1800)){
                    area.lineTo(px,bottom);
                    area.close();
                    previous=-1;
                }
                if(!valid)continue;
                float x=RIGHT-age*(RIGHT-LEFT)/30000f;
                float y=bottom-PLOT_HEIGHT*Math.min(value/max,1);
                if(previous<0){
                    area.moveTo(x,bottom);
                    trace.moveTo(x,y);
                }
                area.lineTo(x,y);
                trace.lineTo(x,y);
                px=x;py=y;previous=time[k];
            }
            if(previous>=0){
                area.lineTo(px,bottom);
                area.close();
            }
            brush.setColor(0xffffffff);
            brush.setShader(wash[row]);
            c.drawPath(area,brush);
            brush.setShader(history[row]);
            brush.setStyle(Paint.Style.STROKE);
            brush.setStrokeWidth(1.6f);
            brush.setStrokeJoin(Paint.Join.ROUND);
            c.drawPath(trace,brush);
            brush.setShader(null);
            brush.setStyle(Paint.Style.FILL);
            brush.setStrokeJoin(Paint.Join.MITER);
            if(previous>=0){
                brush.setColor(rgb|0x40000000);
                c.drawCircle(px,py,3.8f,brush);
                brush.setColor(ink);
                c.drawCircle(px,py,2.1f,brush);
            }
        }
    }
}
