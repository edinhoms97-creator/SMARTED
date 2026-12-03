package smartedtv.full;
public class DropboxUpdatePolicyTest {
    static int count;
    static void check(boolean expected,String pkg,long installed,long archive,String[] a,String[] b) {
        if (DropboxUpdate.compatible("smartedtv.full",pkg,installed,archive,a,b)!=expected) throw new AssertionError("case "+count);
        count++;
    }
    public static void main(String[] args) {
        String[] valid={"real-signing-certificate"};
        check(true,"smartedtv.full",10,11,valid,valid);
        check(true,"smartedtv.full",10,10,valid,valid);
        check(false,"smartedtv.tv",10,11,valid,valid);
        check(false,"smartedtv.full",10,9,valid,valid);
        check(false,"smartedtv.full",10,11,new String[]{"other-certificate"},valid);
        check(false,"smartedtv.full",10,11,null,valid);
        check(false,"smartedtv.full",10,11,new String[]{},new String[]{});
        System.out.println("PASS "+count+" controlled Dropbox native update policy cases; not Android installation tests");
    }
}
