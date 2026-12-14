import com.android.apksig.ApkVerifier;
import java.io.File;
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.HexFormat;
import java.util.List;

/** Verify the APK with Android's own verifier, not its human-readable CLI output. */
public class VerifyApkCertificate {
    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !args[1].matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Expected APK path and normalized SHA-256");
        }
        ApkVerifier.Result result = new ApkVerifier.Builder(new File(args[0])).build().verify();
        if (!result.isVerified()) {
            throw new IllegalStateException("APK cryptographic signature verification failed: " + result.getErrors());
        }
        List<X509Certificate> signers = result.getSignerCertificates();
        if (signers.size() != 1) {
            throw new IllegalStateException("Expected exactly one verified APK signer, found " + signers.size());
        }
        String actual = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(signers.get(0).getEncoded()));
        if (!actual.equals(args[1])) {
            throw new IllegalStateException("APK certificate mismatch: expected " + args[1] + ", actual " + actual);
        }
        System.out.println(actual);
    }
}
