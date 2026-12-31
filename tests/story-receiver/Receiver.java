package test.story;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

// No storage or network permissions. Reads only what the sending app grants.
public final class Receiver extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView text=new TextView(this);
        text.setText("Offline Story Test Receiver");
        setContentView(text);
        Intent send=getIntent();
        Uri uri=send.getParcelableExtra(Intent.EXTRA_STREAM,Uri.class);
        if (!Intent.ACTION_SEND.equals(send.getAction()) || uri==null ||
            !"content".equals(uri.getScheme()) || !"com.podium.air.fileprovider".equals(uri.getAuthority()) ||
            !getPackageName().equals(send.getPackage()) ||
            (send.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION)==0 ||
            send.getClipData()==null || !uri.equals(send.getClipData().getItemAt(0).getUri())) {
            throw new AssertionError("Missing or invalid URI grant");
        }
        String name;
        if ("image/png".equals(send.getType())) name="story.png";
        else if ("video/mp4".equals(send.getType())) name="story.mp4";
        else throw new AssertionError("Unexpected content type");
        File tmp=new File(getFilesDir(),name+".tmp");
        try (InputStream in=getContentResolver().openInputStream(uri);
             FileOutputStream out=new FileOutputStream(tmp)) {
            byte[] data=new byte[32768];
            int n;
            while ((n=in.read(data))!=-1) out.write(data,0,n);
        } catch (Exception e) { throw new AssertionError(e); }
        if (tmp.length()<1024 || !tmp.renameTo(new File(getFilesDir(),name))) throw new AssertionError("Incomplete export");
        text.setText("Received "+name);
    }
}
