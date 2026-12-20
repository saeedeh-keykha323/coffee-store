import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { authApi } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { AuthCard, ErrorText } from '../shared';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  return (
    <AuthCard
      title="ورود به حساب"
      onSubmit={async (event) => {
        event.preventDefault();

        if (submitting) return;

        setSubmitting(true);
        setError('');

        try {
          await login(mobile, password);
          navigate('/account');
        } catch (error: any) {
          const status = error.response?.status;
          const code = error.response?.data?.error?.code;

          setError(
            code === 'invalid_credentials'
              ? 'شماره موبایل یا رمز عبور نادرست است.'
              : status === 429
                ? 'تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.'
                : 'ورود انجام نشد. اتصال و وضعیت سرویس را بررسی کنید.'
          );
        } finally {
          setSubmitting(false);
        }
      }}
    >
      <input
        className="field"
        aria-label="شماره موبایل"
        placeholder="شماره موبایل"
        type="tel"
        autoComplete="tel"
        value={mobile}
        onChange={(event) => setMobile(event.target.value)}
        required
      />

      <input
        className="field"
        aria-label="رمز عبور"
        placeholder="رمز عبور"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        required
      />

      <ErrorText error={error} />

      <button
        type="submit"
        className="btn w-full"
        disabled={submitting}
      >
        {submitting ? 'در حال ورود...' : 'ورود'}
      </button>

      <Link
        to="/forgot-password"
        className="text-sm underline"
      >
        بازیابی رمز عبور
      </Link>

      <div className="text-center text-sm mt-4">
        حساب کاربری ندارید؟{' '}
        <Link
          to="/register"
          className="underline font-medium"
        >
          ثبت‌نام کنید
        </Link>
      </div>
    </AuthCard>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  return (
    <AuthCard
      title="ساخت حساب کاربری"
      onSubmit={async (event) => {
        event.preventDefault();

        if (submitting) return;

        if (password !== confirmation) {
          setError('تکرار رمز عبور مطابقت ندارد.');
          return;
        }

        setSubmitting(true);
        setError('');

        try {
          const response = await authApi.register({
            mobile,
            password,
            first_name: firstName,
            last_name: lastName,
          });

          sessionStorage.setItem(
            'otpChallenge',
            String(response.data.challenge_id)
          );

          navigate('/verify-phone', {
            state: {
              challengeId: response.data.challenge_id,
              developmentOtp: response.data.development_otp || '',
            },
          });
        } catch {
          setError(
            'ثبت‌نام انجام نشد. شماره و رمز عبور را بررسی کنید.'
          );
        } finally {
          setSubmitting(false);
        }
      }}
    >
      <input
        className="field"
        aria-label="نام"
        placeholder="نام"
        autoComplete="given-name"
        value={firstName}
        onChange={(event) => setFirstName(event.target.value)}
        required
      />

      <input
        className="field"
        aria-label="نام خانوادگی"
        placeholder="نام خانوادگی"
        autoComplete="family-name"
        value={lastName}
        onChange={(event) => setLastName(event.target.value)}
        required
      />

      <input
        className="field"
        aria-label="شماره موبایل"
        placeholder="شماره موبایل"
        type="tel"
        autoComplete="tel"
        value={mobile}
        onChange={(event) => setMobile(event.target.value)}
        required
      />

      <input
        className="field"
        aria-label="رمز عبور (حداقل ۱۰ کاراکتر)"
        type="password"
        autoComplete="new-password"
        minLength={10}
        placeholder="رمز عبور (حداقل ۱۰ کاراکتر)"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        required
      />

      <input
        className="field"
        aria-label="تکرار رمز عبور"
        type="password"
        autoComplete="new-password"
        placeholder="تکرار رمز عبور"
        value={confirmation}
        onChange={(event) => setConfirmation(event.target.value)}
        required
      />

      <ErrorText error={error} />

      <button
        type="submit"
        className="btn w-full"
        disabled={submitting}
      >
        {submitting ? 'در حال ثبت‌نام...' : 'دریافت کد تأیید'}
      </button>

      <div className="text-center text-sm mt-4">
        قبلاً ثبت‌نام کرده‌اید؟{' '}
        <Link
          to="/login"
          className="underline font-medium"
        >
          ورود به حساب
        </Link>
      </div>
    </AuthCard>
  );
}

export function VerifyPhonePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { acceptAccessToken } = useAuth();

  const [challengeId, setChallengeId] = useState<
    number | string | undefined
  >(
    location.state?.challengeId ||
      sessionStorage.getItem('otpChallenge') ||
      undefined
  );

  const [code, setCode] = useState(
    location.state?.developmentOtp || ''
  );

  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(60);

  useEffect(() => {
    if (resendSeconds <= 0) return undefined;

    const timer = window.setTimeout(
      () => setResendSeconds((value) => Math.max(0, value - 1)),
      1000
    );

    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  return (
    <AuthCard
      title="تأیید شماره موبایل"
      onSubmit={async (event) => {
        event.preventDefault();

        if (submitting || !challengeId) return;

        setSubmitting(true);
        setError('');

        try {
          const response = await authApi.verify({
            challenge_id: Number(challengeId),
            code,
          });

          await acceptAccessToken(response.data.access);

          sessionStorage.removeItem('otpChallenge');
          navigate('/account');
        } catch {
          setError('کد تأیید نامعتبر یا منقضی شده است.');
        } finally {
          setSubmitting(false);
        }
      }}
    >
      <input
        className="field"
        aria-label="کد تأیید ۶ رقمی"
        inputMode="numeric"
        maxLength={6}
        placeholder="کد ۶ رقمی"
        value={code}
        onChange={(event) => setCode(event.target.value)}
        required
      />

      <ErrorText error={error} />

      <button
        type="submit"
        className="btn w-full"
        disabled={submitting || !challengeId}
      >
        {submitting ? 'در حال بررسی...' : 'تأیید و فعال‌سازی'}
      </button>

      <button
        type="button"
        className="text-sm underline mt-4"
        disabled={!challengeId || resendSeconds > 0 || resending}
        onClick={async () => {
          setResending(true);
          setError('');

          try {
            const response = await authApi.resend(
              Number(challengeId)
            );

            setChallengeId(response.data.challenge_id);

            sessionStorage.setItem(
              'otpChallenge',
              String(response.data.challenge_id)
            );

            setCode(response.data.development_otp || '');
            setResendSeconds(60);
          } catch (requestError: any) {
            setError(
              requestError.response?.data?.error?.message ||
                'ارسال مجدد کد در دسترس نیست.'
            );
          } finally {
            setResending(false);
          }
        }}
      >
        {resending
          ? 'در حال ارسال...'
          : resendSeconds > 0
            ? `ارسال مجدد پس از ${resendSeconds} ثانیه`
            : 'ارسال مجدد کد'}
      </button>
    </AuthCard>
  );
}

export function ForgotPasswordPage() {
  const [mobile, setMobile] = useState('');
  const [code, setCode] = useState('');
  const [token, setToken] = useState('');
  const [password, setPassword] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [requesting, setRequesting] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [saving, setSaving] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(0);

  useEffect(() => {
    if (resendSeconds <= 0) return undefined;

    const timer = window.setTimeout(
      () => setResendSeconds((value) => Math.max(0, value - 1)),
      1000
    );

    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  const requestCode = async () => {
    if (requesting || resendSeconds > 0) return;

    setRequesting(true);
    setError('');

    try {
      const response = await authApi.recover(mobile);

      if (response.data.development_otp) {
        setCode(response.data.development_otp);
      }

      setMessage(
        'در صورت وجود حساب، درخواست بازیابی بررسی خواهد شد.'
      );

      setResendSeconds(60);
    } catch (requestError: any) {
      setError(
        requestError.response?.data?.error?.message ||
          'ارسال کد در دسترس نیست.'
      );
    } finally {
      setRequesting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto card space-y-4">
      <h1 className="text-2xl font-bold">
        بازیابی رمز عبور
      </h1>

      <input
        className="field"
        aria-label="شماره موبایل"
        placeholder="شماره موبایل"
        value={mobile}
        onChange={(event) => setMobile(event.target.value)}
      />

      <button
        type="button"
        className="btn"
        disabled={requesting || resendSeconds > 0 || !mobile}
        onClick={() => void requestCode()}
      >
        {requesting
          ? 'در حال درخواست...'
          : resendSeconds > 0
            ? `ارسال مجدد پس از ${resendSeconds} ثانیه`
            : 'درخواست یا ارسال مجدد کد'}
      </button>

      <input
        className="field"
        aria-label="کد بازیابی ۶ رقمی"
        inputMode="numeric"
        maxLength={6}
        placeholder="کد ۶ رقمی"
        value={code}
        onChange={(event) => setCode(event.target.value)}
      />

      <button
        type="button"
        className="btn"
        disabled={verifying || !mobile || code.length !== 6}
        onClick={async () => {
          setVerifying(true);
          setError('');

          try {
            const response = await authApi.verifyRecovery(
              mobile,
              code
            );

            setToken(response.data.recovery_token);
            setMessage('کد تأیید شد. رمز جدید را وارد کنید.');
          } catch {
            setError('کد نامعتبر است.');
          } finally {
            setVerifying(false);
          }
        }}
      >
        {verifying ? 'در حال بررسی...' : 'تأیید کد'}
      </button>

      {token && (
        <>
          <input
            className="field"
            aria-label="رمز عبور جدید"
            type="password"
            minLength={10}
            placeholder="رمز عبور جدید"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />

          <button
            type="button"
            className="btn"
            disabled={saving || password.length < 10}
            onClick={async () => {
              setSaving(true);
              setError('');

              try {
                await authApi.completeRecovery(token, password);

                setToken('');
                setPassword('');
                setMessage(
                  'رمز عبور تغییر کرد. اکنون می‌توانید وارد شوید.'
                );
              } catch {
                setError('تغییر رمز انجام نشد.');
              } finally {
                setSaving(false);
              }
            }}
          >
            {saving ? 'در حال ذخیره...' : 'ثبت رمز جدید'}
          </button>
        </>
      )}

      <ErrorText error={error} />

      <p role="status">{message}</p>

      <Link to="/login" className="text-sm underline">
        بازگشت به ورود
      </Link>
    </div>
  );
}