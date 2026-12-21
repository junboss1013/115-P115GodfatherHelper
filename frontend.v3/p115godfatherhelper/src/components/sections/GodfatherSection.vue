<template>
  <div class="p115-section-stack">
    <div class="p115-callout p115-callout--info">
      <v-icon size="16" color="primary" icon="mdi-information-outline" class="mt-0.5 flex-shrink-0" />
      <div>
        <div><strong>教父资源转存（仅转存）</strong>：已并入本插件，115 Cookie 直接复用「基础设置」里的 115 Cookie。</div>
        <div>聊天中发送 <code>片名?</code> → 回复 <code>选N?</code> 看资源 → 回复 <code>取N?</code> 转存 115；已去除自动分类/建目录/重命名，统一转存到下面设置的目标目录 CID（留空即 115 根目录）。</div>
      </div>
    </div>

    <AppleSettingsGroup
      title="教父转存开关"
      subtitle="启用后在聊天消息中响应带问号的三级转存指令"
      icon="mdi-movie-open-outline"
    >
      <AppleSettingsRow
        title="启用教父资源转存"
        description="片名? → 选N? → 取N? 转存 115；只做搜索与转存，不做自动分类/重命名"
      >
        <v-switch v-model="config.godfather_enabled" color="success" density="compact" hide-details inset />
      </AppleSettingsRow>
    </AppleSettingsGroup>

    <AppleSettingsGroup
      title="教父站与账号"
      subtitle="教父站地址、登录账号密码（或 Cookie）及浏览器验证"
      icon="mdi-account-key-outline"
    >
      <AppleSettingsRow title="教父站地址" wide-control>
        <v-text-field
          v-model="config.godfather_site_url"
          label="教父站地址"
          placeholder="https://www.xn--wcv59z.com"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="教父站账号" wide-control>
        <v-text-field
          v-model="config.godfather_site_username"
          label="教父站账号（用户名 / 邮箱）"
          autocomplete="username"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="教父站密码" wide-control>
        <v-text-field
          v-model="config.godfather_site_password"
          label="教父站密码"
          :type="showSitePassword ? 'text' : 'password'"
          autocomplete="new-password"
          density="compact"
          variant="outlined"
          hide-details
        >
          <template #append-inner>
            <button
              type="button"
              class="p115-btn p115-btn--ghost p115-btn--icon"
              :aria-label="showSitePassword ? '隐藏密码' : '显示密码'"
              @click="showSitePassword = !showSitePassword"
            >
              <v-icon size="16" :icon="showSitePassword ? 'mdi-eye-off-outline' : 'mdi-eye-outline'" />
            </button>
          </template>
        </v-text-field>
      </AppleSettingsRow>

      <AppleSettingsRow
        title="教父站 Cookie（可选）"
        description="旧版登录方式；填写账号密码时优先用账号密码自动登录"
        wide-control
      >
        <v-text-field
          v-model="config.godfather_site_cookie"
          label="教父站 Cookie（可选）"
          :type="showSiteCookie ? 'text' : 'password'"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        >
          <template #append-inner>
            <button
              type="button"
              class="p115-btn p115-btn--ghost p115-btn--icon"
              :aria-label="showSiteCookie ? '隐藏 Cookie' : '显示 Cookie'"
              @click="showSiteCookie = !showSiteCookie"
            >
              <v-icon size="16" :icon="showSiteCookie ? 'mdi-eye-off-outline' : 'mdi-eye-outline'" />
            </button>
          </template>
        </v-text-field>
      </AppleSettingsRow>

      <AppleSettingsRow
        title="浏览器验证 (PoW)"
        description="站点存在人机验证时，用内置浏览器（playwright + chromium）自动完成登录与验证"
      >
        <v-switch v-model="config.godfather_use_browser" color="primary" density="compact" hide-details inset />
      </AppleSettingsRow>
    </AppleSettingsGroup>

    <AppleSettingsGroup
      title="转存与列表设置"
      subtitle="固定转存目标目录、资源排序与展示条数；不做任何自动建目录/重命名"
      icon="mdi-tray-arrow-down"
    >
      <AppleSettingsRow
        title="转存目标目录 CID"
        description="115 网盘目录 ID；留空表示转存到根目录（0）。不会自动创建 影视库/电影/电视剧 等目录"
        wide-control
      >
        <v-text-field
          v-model="config.godfather_target_cid"
          label="目标目录 CID（留空=根目录）"
          placeholder="0"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="影视列表展示条数" description="片名? 搜索结果最多展示多少部（1-20）" wide-control>
        <v-text-field
          v-model.number="config.godfather_max_results"
          label="展示条数"
          type="number"
          min="1"
          max="20"
          density="compact"
          variant="outlined"
          hide-details
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="画质权重" description="磁力排序时画质分的权重，默认 1.0" wide-control>
        <v-text-field
          v-model.number="config.godfather_quality_weight"
          label="画质权重"
          type="number"
          step="0.1"
          min="0"
          density="compact"
          variant="outlined"
          hide-details
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="做种权重" description="磁力排序时做种数的权重，默认 1.0" wide-control>
        <v-text-field
          v-model.number="config.godfather_seeders_weight"
          label="做种权重"
          type="number"
          step="0.1"
          min="0"
          density="compact"
          variant="outlined"
          hide-details
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="strm-gen 刷新地址（可选）" description="转存成功后 POST 此地址触发刷新，留空则不触发" wide-control>
        <v-text-field
          v-model="config.godfather_webhook_url"
          label="strm-gen 刷新地址"
          placeholder="http://192.168.1.10:5679/refresh"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        />
      </AppleSettingsRow>

      <AppleSettingsRow title="Webhook Token（可选）" description="需与刷新服务的 token 一致" wide-control>
        <v-text-field
          v-model="config.godfather_webhook_token"
          label="Webhook Token"
          density="compact"
          variant="outlined"
          hide-details
          clearable
        />
      </AppleSettingsRow>
    </AppleSettingsGroup>

    <div class="p115-callout p115-callout--info">
      <v-icon size="16" color="primary" icon="mdi-message-text-outline" class="mt-0.5 flex-shrink-0" />
      <div>
        <div><strong>聊天指令（都要带问号 ?/？）：</strong></div>
        <div>• 发送 <code>片名?</code>：模糊搜索并展示影视列表</div>
        <div>• 回复 <code>选N?</code>：查看该影视的资源列表（每页 8 条；<code>上一页?</code>/<code>下一页?</code> 翻页，<code>返回?</code> 换影视）</div>
        <div>• 回复 <code>取N?</code>：转存对应资源到 115；支持多选 <code>取1,3,5?</code> 或 <code>取1-5?</code></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, ref } from 'vue';
import AppleSettingsGroup from '../ui/AppleSettingsGroup.vue';
import AppleSettingsRow from '../ui/AppleSettingsRow.vue';

const config = inject('config');
const showSitePassword = ref(false);
const showSiteCookie = ref(false);
</script>
