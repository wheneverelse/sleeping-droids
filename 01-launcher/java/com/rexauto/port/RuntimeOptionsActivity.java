package com.rexauto.port;

import android.app.*;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.*;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.HashSet;
import static com.rexauto.port.Harbour.*;

public final class RuntimeOptionsActivity extends Activity {
    private EditText editor;
    private TextView feedback;
    private GraphicsSettings settings;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        settings=new GraphicsSettings(this);
        Harbour h=new Harbour(this);
        LinearLayout page=h.stack(true);
        page.setBackgroundColor(INK);
        page.setPadding(h.u(40),h.u(32),h.u(40),h.u(12));
        LinearLayout header=h.stack(false);
        header.addView(h.type("Runtime options",26,PAPER,true));
        h.grow(header);
        header.addView(h.action("+   Add line",false,this::addLine),h.u(148),h.u(44));
        h.gap(header,12);
        header.addView(h.action("Save options",true,this::save),h.u(160),h.u(44));
        page.addView(header,-1,h.u(48));
        TextView hint=h.type("Enter or paste key=value pairs. These override Display settings at the next game launch.",15,MIST,false);
        page.addView(hint,-1,h.u(40));
        editor=new EditText(this);
        editor.setId(0x10203);
        editor.setContentDescription("Runtime overrides");
        editor.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE
                | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        editor.setSingleLine(false);
        editor.setHorizontallyScrolling(false);
        editor.setImeOptions(EditorInfo.IME_FLAG_NO_ENTER_ACTION | EditorInfo.IME_FLAG_NO_EXTRACT_UI
                | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_ACTION_NONE);
        editor.setGravity(Gravity.TOP|Gravity.START);
        editor.setTypeface(Typeface.MONOSPACE);
        editor.setTextSize(0,h.u(17));
        editor.setTextColor(PAPER);
        editor.setHintTextColor(0xff839ca5);
        editor.setHint("# Example overrides\nvsync=true\npresent_effect=bilinear");
        editor.setBackground(h.tile(0xff031117,0xff40717a));
        int pad=h.u(14);
        editor.setPadding(pad,pad,pad,pad);
        editor.setLineSpacing(h.u(5),1);
        editor.setVerticalScrollBarEnabled(true);
        editor.setText(settings.extra());
        editor.setSelection(editor.length());
        page.addView(editor,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout footer=h.stack(false);
        feedback=h.type("",15,SEA,true);
        feedback.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        footer.addView(feedback,new LinearLayout.LayoutParams(0,-2,1));
        footer.addView(h.action("Cancel",false,this::onBackPressed),h.u(110),h.u(40));
        page.addView(footer,-1,h.u(55));
        editor.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){}
            public void afterTextChanged(Editable s){validate();}
        });
        setContentView(page);
        page.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->
            hint.setVisibility(b-t<h.u(310)?View.GONE:View.VISIBLE));
        validate();
    }

    private void addLine(){
        editor.requestFocus();
        editor.append("\n");
        editor.setSelection(editor.length());
    }

    private boolean validate(){
        HashSet<String> keys=new HashSet<>();
        int number=0;
        for(String raw:editor.getText().toString().split("\n")){
            number++;
            String line=raw.trim();
            if(line.isEmpty()||line.startsWith("#")) continue;
            int eq=line.indexOf('=');
            String key=eq<0?"":line.substring(0,eq).trim();
            String message=null;
            if(!key.matches("[a-zA-Z_][a-zA-Z0-9_.-]*")||key.equals("env.")||
                    line.substring(eq+1).trim().isEmpty())message="Enter a key and a value, for example vsync=true.";
            else if(!keys.add(key))message="Duplicate option. Keep one value per key.";
            if(message!=null){
                feedback.setTextColor(0xffff9587);
                feedback.setText("Line "+number+"   /   "+message);
                return false;
            }
        }
        feedback.setTextColor(SEA);
        feedback.setText(keys.size()+(keys.size()==1?" override":" overrides")+"    /    Check detected values in Quick controls.");
        return true;
    }

    private void save(){
        if(!validate())return;
        settings.setExtra(editor.getText().toString());
        setResult(RESULT_OK);
        finish();
    }

    @Override public void onBackPressed(){
        if(editor.getText().toString().equals(settings.extra())){finish();return;}
        new AlertDialog.Builder(this).setTitle("Discard unsaved changes?")
            .setNegativeButton("Keep editing",null).setPositiveButton("Discard",(d,i)->finish()).show();
    }
}
