<template>
  <q-layout view="lHh Lpr lFf" class="login-layout">
    <q-page-container>
      <q-page class="login-page row items-center justify-center q-pa-md">
        <section class="login-card">
          <header class="brand-row">
            <div class="brand-mark">
              <img :src="siteLogo" alt="GridEats" />
            </div>
          </header>

          <div class="welcome-copy">
            <p class="eyebrow">GOOD FOOD, MADE SIMPLE</p>
            <h1>{{ codeSent ? 'Verify your number' : 'Welcome back' }}</h1>
            <p class="description">
              {{
                codeSent
                  ? `Enter the 6-digit code sent to ${phoneNumber}.`
                  : 'Sign in with the phone number linked to your account.'
              }}
            </p>
          </div>

          <q-banner
            v-if="message"
            class="message-banner q-mb-md"
            rounded
            :class="error ? 'message-error' : 'message-success'"
            role="status"
          >
            {{ message }}
          </q-banner>

          <q-form v-if="!codeSent" class="auth-form" @submit.prevent="sendCode">
            <label class="field-label" for="phone-number">Phone number</label>
            <q-input
              id="phone-number"
              v-model.trim="phoneNumber"
              outlined
              type="tel"
              autocomplete="tel"
              inputmode="tel"
              placeholder="+233 24 123 4567"
              maxlength="20"
              :disable="busy"
              lazy-rules
              :rules="[(value) => !!value || 'Enter your phone number']"
            >
              <template #prepend>
                <q-icon name="call" color="grey-6" />
              </template>
            </q-input>
            <q-btn
              class="submit-button full-width"
              color="primary"
              type="submit"
              label="Continue"
              :loading="busy"
              :disable="!phoneNumber"
              no-caps
            />
          </q-form>

          <q-form v-else class="auth-form" @submit.prevent="verifyCode">
            <label class="field-label" for="otp-code">Verification code</label>
            <q-input
              id="otp-code"
              v-model="code"
              outlined
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              placeholder="6-digit code"
              maxlength="6"
              :disable="busy || secondsUntilExpiry === 0"
              @update:model-value="code = String($event).replace(/\D/g, '').slice(0, 6)"
              lazy-rules
              :rules="[(value) => /^\d{6}$/.test(value) || 'Enter the 6-digit code']"
            >
              <template #prepend>
                <q-icon name="lock" color="grey-6" />
              </template>
            </q-input>
            <div class="timer-row">
              <span>
                {{
                  secondsUntilExpiry
                    ? `Code expires in ${formatTime(secondsUntilExpiry)}`
                    : 'Code expired'
                }}
              </span>
              <button
                class="text-action"
                type="button"
                :disabled="busy || secondsUntilResend > 0"
                @click="sendCode"
              >
                {{
                  secondsUntilResend > 0
                    ? `Resend in ${formatTime(secondsUntilResend)}`
                    : 'Resend code'
                }}
              </button>
            </div>
            <q-btn
              class="submit-button full-width"
              color="primary"
              type="submit"
              label="Verify and sign in"
              :loading="busy"
              :disable="code.length !== 6 || secondsUntilExpiry === 0"
              no-caps
            />
            <q-btn
              class="full-width change-number"
              flat
              label="Change phone number"
              :disable="busy"
              no-caps
              @click="changeNumber"
            />
          </q-form>

          <p class="privacy-note">
            <q-icon name="verified_user" size="16px" />
            Secure sign-in for existing GridEats accounts
          </p>
        </section>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { useRouter } from 'vue-router';

import { requestOTP, verifyOTP } from '@/services/auth';
import siteLogo from '@/assets/logo.png';

const router = useRouter();
const phoneNumber = ref('');
const code = ref('');
const codeSent = ref(false);
const busy = ref(false);
const error = ref(false);
const message = ref('');
const secondsUntilExpiry = ref(0);
const secondsUntilResend = ref(0);
let countdown: ReturnType<typeof setInterval> | undefined;

function startCountdown(expiresIn: number, resendAfter: number) {
  if (countdown) clearInterval(countdown);
  secondsUntilExpiry.value = expiresIn;
  secondsUntilResend.value = resendAfter;
  countdown = setInterval(() => {
    if (secondsUntilExpiry.value > 0) secondsUntilExpiry.value -= 1;
    if (secondsUntilResend.value > 0) secondsUntilResend.value -= 1;
    if (secondsUntilExpiry.value === 0 && secondsUntilResend.value === 0) {
      clearInterval(countdown);
      countdown = undefined;
    }
  }, 1000);
}

async function sendCode() {
  busy.value = true;
  error.value = false;
  message.value = '';
  try {
    const result = await requestOTP(phoneNumber.value);
    codeSent.value = true;
    code.value = '';
    message.value = result.detail;
    startCountdown(result.expires_in, result.resend_after);
  } catch (reason) {
    error.value = true;
    message.value =
      reason instanceof Error ? reason.message : 'Unable to send a verification code.';
  } finally {
    busy.value = false;
  }
}

async function verifyCode() {
  busy.value = true;
  error.value = false;
  message.value = '';
  try {
    const session = await verifyOTP(phoneNumber.value, code.value);
    sessionStorage.setItem('eatery_access', session.access);
    sessionStorage.setItem('eatery_refresh', session.refresh);
    sessionStorage.setItem('eatery_role', session.role);
    await router.replace({ name: session.role });
  } catch (reason) {
    error.value = true;
    message.value = reason instanceof Error ? reason.message : 'Unable to verify this code.';
  } finally {
    busy.value = false;
  }
}

function changeNumber() {
  if (countdown) clearInterval(countdown);
  countdown = undefined;
  codeSent.value = false;
  code.value = '';
  message.value = '';
  secondsUntilExpiry.value = 0;
  secondsUntilResend.value = 0;
}

function formatTime(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(remainingSeconds).padStart(2, '0')}`;
}

onBeforeUnmount(() => {
  if (countdown) clearInterval(countdown);
});
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  background:
    radial-gradient(ellipse at 10% 12%, rgba(221, 231, 210, 0.6), transparent 35%), #f6f7f2;
}

.login-card {
  width: min(100%, 440px);
  padding: 38px;
  border: 1px solid #e8ebe2;
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 24px 70px rgba(29, 48, 36, 0.09);
}

.brand-row {
  display: flex;
  justify-content: center;
  color: #173c32;
}

.brand-mark {
  width: min(100%, 230px);
}

.brand-mark img {
  display: block;
  width: 100%;
  height: auto;
  object-fit: contain;
}

.welcome-copy {
  margin: 40px 0 28px;
}

.eyebrow {
  margin: 0 0 10px;
  color: #708579;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 1.5px;
}

h1 {
  margin: 0;
  color: #1d3028;
  font-size: clamp(29px, 7vw, 35px);
  font-weight: 700;
  letter-spacing: -1.2px;
}

.description {
  margin: 10px 0 0;
  color: #737d77;
  font-size: 14px;
  line-height: 1.6;
}

.field-label {
  display: block;
  margin-bottom: 8px;
  color: #34443c;
  font-size: 13px;
  font-weight: 600;
}

.submit-button {
  min-height: 48px;
  margin-top: 16px;
  border-radius: 12px;
  font-weight: 650;
}

.timer-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 2px;
  color: #78827c;
  font-size: 12px;
}

.text-action {
  padding: 0;
  border: 0;
  background: none;
  color: #2f6954;
  cursor: pointer;
  font: inherit;
  font-weight: 600;
}

.text-action:disabled {
  color: #a4aaa6;
  cursor: default;
}

.change-number {
  margin-top: 8px;
  color: #52635a;
}

.message-banner {
  font-size: 13px;
}

.message-error {
  background: #fff0ed;
  color: #9c3024;
}

.message-success {
  background: #edf5ef;
  color: #315d43;
}

.privacy-note {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  margin: 28px 0 0;
  color: #87918a;
  font-size: 11px;
}

@media (max-width: 480px) {
  .login-card {
    padding: 28px 22px;
    border-radius: 18px;
  }
}
</style>
