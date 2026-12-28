<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
        <div class="title-description">
          {{ $t("settings.description") }}
        </div>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="isRouteMissing">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('settings.no_route_title')"
          :description="$t('settings.no_route_description')"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <!-- novalidate: the browser check would stop Save before the bar shows the refused fields -->
        <cv-form
          novalidate
          @submit.prevent="configureModule"
          @mousedown.capture="markPointerPress"
          @focusin="keepFocusClear"
          :class="[
            'settings-form',
            { 'save-failed': error.configureModule || isSaveRefused },
          ]"
        >
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_access") }}</h3>
              <p>{{ $t("settings.web_access_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.host')"
                placeholder="www.example.org"
                v-model.trim="host"
                class="mg-bottom maxwidth"
                :invalid-message="$t(error.host)"
                :disabled="stillLoading"
                ref="host"
              />
              <NsToggle
                value="letsEncrypt"
                :label="core.$t('apps_lets_encrypt.request_https_certificate')"
                v-model="isLetsEncryptEnabled"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="lets_encrypt"
              >
                <template #tooltip>
                  <div class="mg-bottom-sm">
                    {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                  </div>
                  <div class="mg-bottom-sm">
                    <cv-link @click="goToCertificates">
                      {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                    </cv-link>
                  </div>
                </template>
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsInlineNotification
                v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
                kind="warning"
                :title="
                  core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                "
                :description="
                  core.$t(
                    'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                    {
                      node: status.node_ui_name
                        ? status.node_ui_name
                        : status.node,
                    }
                  )
                "
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsInlineNotification
                v-if="validationErrorDetails.length"
                kind="error"
                :title="core.$t('apps_lets_encrypt.cannot_obtain_certificate')"
                :showCloseButton="false"
                class="maxwidth"
                ref="certificateError"
              >
                <template #description>
                  <div class="flex flex-col gap-2">
                    <div
                      v-for="(detail, index) in validationErrorDetails"
                      :key="index"
                    >
                      {{ detail }}
                    </div>
                  </div>
                </template>
              </NsInlineNotification>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_server") }}</h3>
              <p>{{ $t("settings.web_server_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.document_root')"
                placeholder="public"
                v-model.trim="documentRoot"
                :helper-text="$t('settings.document_root_helper')"
                :invalid-message="$t(error.document_root)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="document_root"
              />
              <NsComboBox
                v-model="nginxPreset"
                :title="$t('settings.nginx_preset')"
                :label="$t('settings.choose_nginx_preset')"
                :options="nginxPresetOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.nginx_preset)"
                :helper-text="$t('settings.nginx_preset_helper')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="nginx_preset"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.php") }}</h3>
              <p>{{ $t("settings.php_description") }}</p>
            </div>
            <div class="section-body">
              <NsComboBox
                v-model="phpVersion"
                :title="$t('settings.php_version')"
                :label="$t('settings.choose_php_version')"
                :options="phpVersionOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.php_version)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="php_version"
              />
              <h4 class="mg-bottom-md mg-top">
                {{ $t("settings.php_tuning") }}
              </h4>
              <!-- NsSlider reads invalidMessage only when it renders: the key re-renders it on a new error -->
              <NsSlider
                :label="$t('settings.php_memory_limit')"
                min="128"
                max="4096"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="phpMemoryLimitMib"
                :unitLabel="$t('settings.unit_mib')"
                :invalidMessage="$t(error.php_memory_limit)"
                :key="'php_memory_limit-' + error.php_memory_limit"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="php_memory_limit"
              />
              <NsSlider
                :label="$t('settings.php_upload_max_filesize')"
                min="2"
                max="2048"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="phpUploadMaxFilesizeMib"
                :unitLabel="$t('settings.unit_mib')"
                :invalidMessage="$t(error.php_upload_max_filesize)"
                :key="
                  'php_upload_max_filesize-' + error.php_upload_max_filesize
                "
                :disabled="stillLoading"
                class="mg-bottom"
                ref="php_upload_max_filesize"
              />
              <NsSlider
                :label="$t('settings.php_max_execution_time')"
                min="1"
                max="3600"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="phpMaxExecutionTime"
                :unitLabel="$t('settings.unit_seconds')"
                :showUnlimited="true"
                :isUnlimited="isExecutionTimeUnlimited"
                :unlimitedLabel="$t('settings.unlimited')"
                :limitedLabel="$t('settings.limited')"
                @unlimited="isExecutionTimeUnlimited = $event"
                :invalidMessage="$t(error.php_max_execution_time)"
                :key="'php_max_execution_time-' + error.php_max_execution_time"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="php_max_execution_time"
              />
              <NsComboBox
                v-model="phpTimezone"
                :title="$t('settings.php_timezone')"
                :label="$t('settings.choose_php_timezone')"
                :options="timezoneOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.php_timezone)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="php_timezone"
              />
              <NsSlider
                :label="$t('settings.fpm_pm_max_children')"
                min="1"
                max="100"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="fpmPmMaxChildren"
                :invalidMessage="$t(error.fpm_pm_max_children)"
                :key="'fpm_pm_max_children-' + error.fpm_pm_max_children"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="fpm_pm_max_children"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.database") }}</h3>
              <p>{{ $t("settings.database_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.db_name')"
                placeholder="app"
                v-model.trim="dbName"
                :helper-text="$t('settings.db_name_helper')"
                :invalid-message="$t(error.db_name)"
                :disabled="stillLoading || isDbPasswordSet"
                class="mg-bottom maxwidth"
                ref="db_name"
              />
              <NsTextInput
                :label="$t('settings.db_user')"
                placeholder="app"
                v-model.trim="dbUser"
                :helper-text="$t('settings.db_user_helper')"
                :invalid-message="$t(error.db_user)"
                :disabled="stillLoading || isDbPasswordSet"
                class="mg-bottom maxwidth"
                ref="db_user"
              />
              <div
                v-if="isDbPasswordSet && !isChangeDbPassword"
                class="mg-bottom"
              >
                <div class="bx--label">{{ $t("settings.db_password") }}</div>
                <div class="password-row">
                  <span aria-hidden="true">••••••••</span>
                  <NsButton
                    type="button"
                    kind="ghost"
                    :icon="Password20"
                    :disabled="stillLoading"
                    @click="startDbPasswordChange"
                    >{{ $t("settings.change_db_password") }}</NsButton
                  >
                </div>
              </div>
              <template v-if="isDbPasswordActive">
                <NsPasswordInput
                  key="dbPassword"
                  v-model="dbPassword"
                  :newPasswordLabel="$t('settings.db_password')"
                  :confirmPasswordLabel="$t('settings.db_password_confirm')"
                  :newPasswordInvalidMessage="$t(error.db_password)"
                  :confirmPasswordInvalidMessage="$t(error.db_password_confirm)"
                  :passwordHideLabel="core.$t('password.hide_password')"
                  :passwordShowLabel="core.$t('password.show_password')"
                  :lengthLabel="core.$t('password.long_enough')"
                  :lowercaseLabel="core.$t('password.lowercase_letter')"
                  :uppercaseLabel="core.$t('password.uppercase_letter')"
                  :numberLabel="core.$t('password.number')"
                  :symbolLabel="core.$t('password.symbol')"
                  :equalLabel="core.$t('password.equal')"
                  :focus="focusDbPasswordField"
                  :minLength="8"
                  :disabled="stillLoading"
                  @passwordValidation="onDbPasswordValidation"
                  class="mg-bottom maxwidth"
                />
                <NsButton
                  v-if="isDbPasswordSet"
                  type="button"
                  kind="ghost"
                  :disabled="stillLoading"
                  @click="isChangeDbPassword = false"
                  class="mg-bottom"
                  >{{ $t("settings.cancel_password_change") }}</NsButton
                >
              </template>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.admin_account") }}</h3>
              <p>{{ $t("settings.admin_account_info_description") }}</p>
            </div>
            <div class="section-body">
              <div
                v-if="isAdminPasswordSet && !isChangeAdminPassword"
                class="mg-bottom"
              >
                <div class="bx--label">{{ $t("settings.admin_password") }}</div>
                <div class="password-row">
                  <span aria-hidden="true">••••••••</span>
                  <NsButton
                    type="button"
                    kind="ghost"
                    :icon="Password20"
                    :disabled="stillLoading"
                    @click="startAdminPasswordChange"
                    >{{ $t("settings.change_admin_password") }}</NsButton
                  >
                </div>
              </div>
              <template v-if="isAdminPasswordActive">
                <NsPasswordInput
                  key="adminPassword"
                  v-model="adminPassword"
                  :newPasswordLabel="$t('settings.admin_password')"
                  :confirmPasswordLabel="$t('settings.admin_password_confirm')"
                  :newPasswordInvalidMessage="$t(error.admin_password)"
                  :confirmPasswordInvalidMessage="
                    $t(error.admin_password_confirm)
                  "
                  :passwordHideLabel="core.$t('password.hide_password')"
                  :passwordShowLabel="core.$t('password.show_password')"
                  :lengthLabel="core.$t('password.long_enough')"
                  :lowercaseLabel="core.$t('password.lowercase_letter')"
                  :uppercaseLabel="core.$t('password.uppercase_letter')"
                  :numberLabel="core.$t('password.number')"
                  :symbolLabel="core.$t('password.symbol')"
                  :equalLabel="core.$t('password.equal')"
                  :focus="focusAdminPasswordField"
                  :minLength="8"
                  :disabled="stillLoading"
                  @passwordValidation="onAdminPasswordValidation"
                  class="mg-bottom maxwidth"
                />
                <NsButton
                  v-if="isAdminPasswordSet"
                  type="button"
                  kind="ghost"
                  :disabled="stillLoading"
                  @click="isChangeAdminPassword = false"
                  class="mg-bottom"
                  >{{ $t("settings.cancel_password_change") }}</NsButton
                >
              </template>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="phpmyadminEnabled"
                  :label="$t('settings.phpmyadmin')"
                  v-model="isPhpmyadminEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.phpmyadmin_tooltip") }}
                </div>
              </div>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.user_domain_title") }}</h3>
              <p>{{ $t("settings.user_domain_description") }}</p>
            </div>
            <div class="section-body">
              <NsInlineNotification
                v-if="isConfigLoaded && !userDomainOptions.length"
                kind="info"
                :title="$t('settings.no_user_domain_title')"
                :description="$t('settings.no_user_domain_description')"
                :actionLabel="$t('settings.go_to_domains')"
                @action="goToDomains"
                :showCloseButton="false"
                class="maxwidth"
              />
              <template v-else>
                <div class="mg-bottom maxwidth">
                  <NsToggle
                    value="ldapEnabled"
                    :label="$t('settings.ldap_credentials')"
                    v-model="isLdapEnabled"
                    :disabled="stillLoading"
                    :formItem="false"
                  >
                    <template slot="text-left">{{
                      $t("settings.disabled")
                    }}</template>
                    <template slot="text-right">{{
                      $t("settings.enabled")
                    }}</template>
                  </NsToggle>
                  <div class="bx--form__helper-text">
                    {{ $t("settings.ldap_credentials_tooltip") }}
                  </div>
                </div>
                <NsComboBox
                  v-if="isLdapEnabled"
                  v-model="userDomain"
                  :title="$t('settings.user_domain')"
                  :label="$t('settings.choose_user_domain')"
                  :options="userDomainOptions"
                  :autoFilter="true"
                  :autoHighlight="true"
                  :invalid-message="$t(error.user_domain)"
                  :disabled="stillLoading"
                  class="mg-bottom maxwidth"
                  ref="user_domain"
                />
                <NsInlineNotification
                  v-if="isConfigLoaded && isLdapEnabled && isUserDomainMissing"
                  kind="warning"
                  :title="$t('settings.user_domain_missing_title')"
                  :description="$t('settings.user_domain_missing_description')"
                  :showCloseButton="false"
                  class="maxwidth"
                />
              </template>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.mail") }}</h3>
              <p>{{ $t("settings.mail_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.mail_from')"
                :placeholder="mailFromPlaceholder"
                v-model.trim="mailFrom"
                :helper-text="mailFromHelper"
                :invalid-message="$t(error.mail_from)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="mail_from"
              />
              <NsInlineNotification
                v-if="isConfigLoaded && !smarthost.enabled"
                kind="warning"
                :title="$t('settings.smarthost_disabled_title')"
                :description="$t('settings.smarthost_disabled_description')"
                :actionLabel="$t('settings.go_to_smarthost')"
                @action="goToSmarthost"
                :showCloseButton="false"
                class="maxwidth"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.site_files") }}</h3>
              <p>{{ $t("settings.site_files_description") }}</p>
            </div>
            <div class="section-body">
              <h4 class="mg-bottom-md">{{ $t("settings.custom_files") }}</h4>
              <p class="mg-bottom maxwidth custom-files">
                {{
                  $t("settings.custom_files_description", {
                    instance: instanceName,
                  })
                }}
              </p>
              <h4 class="mg-bottom-md mg-top">
                {{ $t("settings.file_permissions") }}
              </h4>
              <p class="mg-bottom maxwidth">
                {{ $t("settings.file_permissions_description") }}
              </p>
              <NsButton
                type="button"
                kind="tertiary"
                :icon="Reset20"
                :disabled="stillLoading || !isDbPasswordSet"
                @click="isShownResetPermissionsModal = true"
                >{{ $t("settings.reset_permissions") }}</NsButton
              >
            </div>
          </cv-tile>
          <!-- Sticky stops at its parent: keep the bar a child of the form -->
          <div ref="saveBar" class="save-bar">
            <NsInlineNotification
              v-if="isSaveRefused"
              kind="error"
              :title="$t('error.validation_error')"
              :description="refusedFields.join(', ')"
              :showCloseButton="false"
              class="save-error"
            />
            <NsInlineNotification
              v-if="error.configureModule"
              kind="error"
              :title="$t('action.configure-module')"
              :description="error.configureModule"
              :showCloseButton="false"
              class="save-error"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="stillLoading || !isConfigLoaded"
              >{{ $t("settings.save") }}</NsButton
            >
          </div>
        </cv-form>
      </cv-column>
    </cv-row>
    <ResetPermissionsModal
      :visible="isShownResetPermissionsModal"
      @hide="isShownResetPermissionsModal = false"
    />
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import ResetPermissionsModal from "@/components/ResetPermissionsModal.vue";
import Reset20 from "@carbon/icons-vue/es/reset/20";

const PHP_VERSIONS = ["8.6", "8.5", "8.4", "8.3", "8.2"];
// PHP size like 512M, 1G or 1536K, in whole MiB for the sliders
function sizeToMib(size) {
  const factor = { K: 1 / 1024, M: 1, G: 1024 }[size.slice(-1).toUpperCase()];
  return Math.max(1, Math.ceil(parseInt(size, 10) * factor));
}
const NAME_PATTERN = /^[A-Za-z0-9_]+$/;
const RESERVED_USERS = ["root", "admin", "mysql", "mariadb.sys", "healthcheck"];
// The fields that can be refused, in the order of the page, with their label
const FIELD_LABELS = {
  host: "settings.host",
  lets_encrypt: "apps_lets_encrypt.request_https_certificate",
  document_root: "settings.document_root",
  nginx_preset: "settings.nginx_preset",
  php_version: "settings.php_version",
  php_memory_limit: "settings.php_memory_limit",
  php_upload_max_filesize: "settings.php_upload_max_filesize",
  php_max_execution_time: "settings.php_max_execution_time",
  php_timezone: "settings.php_timezone",
  fpm_pm_max_children: "settings.fpm_pm_max_children",
  db_name: "settings.db_name",
  db_user: "settings.db_user",
  db_password: "settings.db_password",
  db_password_confirm: "settings.db_password_confirm",
  admin_password: "settings.admin_password",
  admin_password_confirm: "settings.admin_password_confirm",
  user_domain: "settings.user_domain",
  mail_from: "settings.mail_from",
};

export default {
  name: "Settings",
  components: { ResetPermissionsModal },
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      Reset20,
      isShownResetPermissionsModal: false,
      q: {
        page: "settings",
      },
      status: {},
      validationErrorDetails: [],
      urlCheckInterval: null,
      isConfigLoaded: false,
      isSaveRefused: false,
      refusedFields: [],
      pointerPress: false,
      host: "",
      configuredHost: "",
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      isRouteConfigured: true,
      // empty until the configuration loads: NsComboBox shows the label only when the value changes
      nginxPreset: "",
      phpVersion: "",
      documentRoot: "",
      // the sliders hold plain numbers, sizes in MiB
      phpMemoryLimitMib: "512",
      phpUploadMaxFilesizeMib: "100",
      phpMaxExecutionTime: "600",
      isExecutionTimeUnlimited: false,
      phpTimezone: "",
      fpmPmMaxChildren: "10",
      dbName: "",
      dbUser: "",
      dbPassword: "",
      isDbPasswordSet: false,
      isChangeDbPassword: false,
      dbPasswordValidation: null,
      focusDbPasswordField: { element: "" },
      adminPassword: "",
      isAdminPasswordSet: false,
      isChangeAdminPassword: false,
      adminPasswordValidation: null,
      focusAdminPasswordField: { element: "" },
      isPhpmyadminEnabled: true,
      isLdapEnabled: false,
      userDomain: "",
      configuredUserDomain: "",
      userDomains: [],
      smarthost: { enabled: false, host: "" },
      mailFrom: "",
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        getStatus: "",
        host: "",
        lets_encrypt: "",
        nginx_preset: "",
        document_root: "",
        php_version: "",
        php_memory_limit: "",
        php_upload_max_filesize: "",
        php_max_execution_time: "",
        php_timezone: "",
        fpm_pm_max_children: "",
        db_name: "",
        db_user: "",
        db_password: "",
        db_password_confirm: "",
        admin_password: "",
        admin_password_confirm: "",
        user_domain: "",
        mail_from: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    stillLoading() {
      // Not getStatus: a disabled NsSlider drops the value set by the configuration
      return this.loading.getConfiguration || this.loading.configureModule;
    },
    isDbPasswordActive() {
      // before the configuration loads every instance looks unconfigured
      if (this.loading.getConfiguration) {
        return false;
      }
      return !this.isDbPasswordSet || this.isChangeDbPassword;
    },
    isAdminPasswordActive() {
      if (this.loading.getConfiguration) {
        return false;
      }
      return !this.isAdminPasswordSet || this.isChangeAdminPassword;
    },
    isRouteMissing() {
      // a first configuration has no route yet: a saved host without route means a clone of an older release
      return (
        !this.loading.getConfiguration &&
        this.configuredHost &&
        !this.isRouteConfigured
      );
    },
    nginxPresetOptions() {
      return ["generic", "wordpress"].map((value) => ({
        name: value,
        label: this.$t("settings.nginx_preset_" + value),
        value,
      }));
    },
    timezoneOptions() {
      // Older browsers have no list: offer UTC and the current zone only
      const zones = new Set(
        typeof Intl.supportedValuesOf === "function"
          ? Intl.supportedValuesOf("timeZone")
          : []
      );
      // UTC is not in the canonical list, and a zone set from the API may be missing too
      zones.add("UTC");
      if (this.phpTimezone) {
        zones.add(this.phpTimezone);
      }
      return [...zones].sort().map((zone) => ({
        name: zone,
        label: zone,
        value: zone,
      }));
    },
    phpVersionOptions() {
      const notes = { 8.6: "php_experimental", 8.2: "php_obsolete" };
      return PHP_VERSIONS.map((value) => ({
        name: value,
        label:
          "PHP " +
          value +
          (notes[value]
            ? " (" + this.$t("settings." + notes[value]) + ")"
            : ""),
        value,
      }));
    },
    userDomainOptions() {
      // keep the saved domain selectable while it is not in the cluster
      const domains = new Set(this.userDomains);
      if (this.configuredUserDomain) {
        domains.add(this.configuredUserDomain);
      }
      return [...domains].sort().map((domain) => ({
        name: domain,
        label: domain,
        value: domain,
      }));
    },
    isUserDomainMissing() {
      return !!this.userDomain && !this.userDomains.includes(this.userDomain);
    },
    mailFromPlaceholder() {
      return "noreply@" + (this.host || "www.example.org");
    },
    mailFromHelper() {
      if (!this.loading.getConfiguration && this.smarthost.enabled) {
        return this.$t("settings.mail_from_helper_smarthost", {
          host: this.smarthost.host,
        });
      }
      return this.$t("settings.mail_from_helper");
    },
  },
  watch: {
    dbPassword() {
      this.error.db_password = "";
      this.error.db_password_confirm = "";
    },
    isChangeDbPassword() {
      this.dbPassword = "";
      this.error.db_password = "";
      this.error.db_password_confirm = "";
    },
    adminPassword() {
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
    },
    isChangeAdminPassword() {
      this.adminPassword = "";
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
    },
  },
  created() {
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
    },
    goToSmarthost() {
      this.core.$router.push("/settings/smarthost");
    },
    goToDomains() {
      this.core.$router.push("/domains");
    },
    startDbPasswordChange() {
      this.isChangeDbPassword = true;
      this.$nextTick(() => {
        this.focusDbPasswordField = { element: "newPassword" };
      });
    },
    startAdminPasswordChange() {
      this.isChangeAdminPassword = true;
      this.$nextTick(() => {
        this.focusAdminPasswordField = { element: "newPassword" };
      });
    },
    onDbPasswordValidation(validation) {
      this.dbPasswordValidation = validation;
    },
    onAdminPasswordValidation(validation) {
      this.adminPasswordValidation = validation;
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
        return;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.isConfigLoaded = false;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
        return;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.host = config.host;
      this.configuredHost = config.host;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.isRouteConfigured = config.route_configured;
      this.nginxPreset = config.nginx_preset;
      this.documentRoot = config.document_root;
      this.phpVersion = config.php_version;
      this.phpMemoryLimitMib = String(sizeToMib(config.php_memory_limit));
      this.phpUploadMaxFilesizeMib = String(
        sizeToMib(config.php_upload_max_filesize)
      );
      this.isExecutionTimeUnlimited = config.php_max_execution_time === 0;
      this.phpMaxExecutionTime = String(config.php_max_execution_time || 600);
      this.phpTimezone = config.php_timezone;
      this.fpmPmMaxChildren = String(config.fpm_pm_max_children);
      this.dbName = config.db_name;
      this.dbUser = config.db_user;
      this.isDbPasswordSet = config.db_password_set;
      this.isAdminPasswordSet = config.admin_password_set;
      this.isPhpmyadminEnabled = config.phpmyadmin_enabled;
      this.userDomains = config.user_domains_list;
      this.configuredUserDomain = config.user_domain;
      this.isLdapEnabled = !!config.user_domain;
      this.userDomain = config.user_domain;
      this.smarthost = config.smarthost;
      this.mailFrom = config.mail_from;
      this.isChangeDbPassword = false;
      this.isChangeAdminPassword = false;
      this.dbPassword = "";
      this.adminPassword = "";

      this.isConfigLoaded = true;
      this.loading.getConfiguration = false;
      // A reload after a save must not jump back to the top of the page
      if (!config.host) {
        this.focusElement("host");
      }
    },
    isStrongPassword(v) {
      return (
        v &&
        v.isLengthOk &&
        v.isLowercaseOk &&
        v.isUppercaseOk &&
        v.isNumberOk &&
        v.isSymbolOk
      );
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.validationErrorDetails = [];
      this.isSaveRefused = false;
      this.refusedFields = [];
      const refused = [];

      const fail = (field, message) => {
        this.error[field] = message;
        refused.push(field);
      };

      if (!this.host) {
        fail("host", "common.required");
      }
      if (!this.nginxPreset) {
        fail("nginx_preset", "common.required");
      }
      if (
        !/^(([A-Za-z0-9_-][A-Za-z0-9._-]*|\.[A-Za-z0-9_-][A-Za-z0-9._-]*|\.\.[A-Za-z0-9._-]+)(\/([A-Za-z0-9_-][A-Za-z0-9._-]*|\.[A-Za-z0-9_-][A-Za-z0-9._-]*|\.\.[A-Za-z0-9._-]+))*)?$/.test(
          this.documentRoot.replace(/^\/+|\/+$/g, "")
        )
      ) {
        fail("document_root", "settings.document_root_invalid");
      }
      if (!this.phpVersion) {
        fail("php_version", "common.required");
      }
      const isCount = (value) => /^[1-9][0-9]*$/.test(value);
      for (const [field, value, low, high] of [
        ["php_memory_limit", this.phpMemoryLimitMib, 128, 4096],
        ["php_upload_max_filesize", this.phpUploadMaxFilesizeMib, 2, 2048],
      ]) {
        if (!isCount(value)) {
          fail(field, "settings.size_invalid");
        } else if (Number(value) < low || Number(value) > high) {
          fail(field, `settings.${field}_out_of_range`);
        }
      }
      if (
        isCount(this.phpMemoryLimitMib) &&
        isCount(this.phpUploadMaxFilesizeMib) &&
        Number(this.phpMemoryLimitMib) <= Number(this.phpUploadMaxFilesizeMib)
      ) {
        fail("php_memory_limit", "settings.php_memory_limit_too_low");
      }
      if (
        !this.isExecutionTimeUnlimited &&
        (!isCount(this.phpMaxExecutionTime) ||
          Number(this.phpMaxExecutionTime) > 3600)
      ) {
        fail(
          "php_max_execution_time",
          "settings.php_max_execution_time_invalid"
        );
      }
      if (!this.phpTimezone) {
        fail("php_timezone", "common.required");
      }
      if (
        !isCount(this.fpmPmMaxChildren) ||
        Number(this.fpmPmMaxChildren) > 100
      ) {
        fail("fpm_pm_max_children", "settings.fpm_pm_max_children_invalid");
      }
      if (!NAME_PATTERN.test(this.dbName) || this.dbName.length > 64) {
        fail("db_name", "settings.db_name_invalid");
      }
      if (
        !NAME_PATTERN.test(this.dbUser) ||
        this.dbUser.length > 32 ||
        RESERVED_USERS.includes(this.dbUser)
      ) {
        fail("db_user", "settings.db_user_invalid");
      }
      for (const [prefix, active, password, validation] of [
        [
          "db",
          this.isDbPasswordActive,
          this.dbPassword,
          this.dbPasswordValidation,
        ],
        [
          "admin",
          this.isAdminPasswordActive,
          this.adminPassword,
          this.adminPasswordValidation,
        ],
      ]) {
        if (!active) {
          continue;
        }
        if (!password) {
          fail(`${prefix}_password`, `settings.${prefix}_password_required`);
        } else if (!this.isStrongPassword(validation)) {
          fail(`${prefix}_password`, `settings.${prefix}_password_too_weak`);
        } else if (!validation.isEqualOk) {
          fail(
            `${prefix}_password_confirm`,
            `settings.${prefix}_password_mismatch`
          );
        }
      }
      if (this.isLdapEnabled && !this.userDomain) {
        fail("user_domain", "common.required");
      }
      if (!refused.length) {
        return true;
      }
      this.showRefusedFields(refused);
      return false;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      const refused = [];
      const others = [];
      for (const validationError of validationErrors) {
        if (validationError.details) {
          // Only the certificate request has details, shown under its switch
          this.validationErrorDetails = validationError.details
            .split("\n")
            .filter((detail) => detail.trim() !== "");
          refused.push("lets_encrypt");
          continue;
        }
        const param = validationError.parameter;
        let message = "settings." + validationError.error;
        if (param === "mail_from") {
          // The schema reports several codes for one wrong address
          message = "settings.mail_from_format";
        } else if (!this.$te(message)) {
          message = "error.validation_error";
        }
        if (this.hasErrorPlace(param)) {
          this.error[param] = message;
          refused.push(param);
        } else if (FIELD_LABELS[param]) {
          others.push(`${this.fieldLabel(param)}: ${this.$t(message)}`);
        } else {
          others.push(this.$t(message));
        }
      }
      this.showRefusedFields(refused, others);
    },
    // Whether the page can show a message next to this field right now
    hasErrorPlace(name) {
      if (name === "lets_encrypt") {
        return false;
      }
      if (name.startsWith("db_password")) {
        return this.isDbPasswordActive;
      }
      if (name.startsWith("admin_password")) {
        return this.isAdminPasswordActive;
      }
      if (name === "user_domain") {
        return this.isLdapEnabled && this.userDomainOptions.length > 0;
      }
      return name in FIELD_LABELS;
    },
    fieldLabel(name) {
      const key = FIELD_LABELS[name];
      return name === "lets_encrypt" ? this.core.$t(key) : this.$t(key);
    },
    // Name the refused fields in the bar: they can be out of the screen
    showRefusedFields(names, others = []) {
      const refused = Object.keys(FIELD_LABELS).filter((name) =>
        names.includes(name)
      );
      this.isSaveRefused = true;
      this.refusedFields = refused.map(this.fieldLabel).concat(others);
      if (refused.length) {
        this.goToField(refused[0]);
      }
    },
    goToField(name) {
      // Not nextTick: some components render their message one update later
      setTimeout(() => {
        if (name === "lets_encrypt") {
          this.$refs.certificateError.$el.scrollIntoView({ block: "center" });
        } else if (name.startsWith("db_password")) {
          this.focusDbPasswordField = { element: this.passwordElement(name) };
        } else if (name.startsWith("admin_password")) {
          this.focusAdminPasswordField = {
            element: this.passwordElement(name),
          };
        } else {
          const component = this.$refs[name];
          component.focus();
          if (component.$el.contains(document.activeElement)) {
            // An already focused field gets no focus event
            this.showAboveSaveBar(document.activeElement);
          } else {
            // A locked field cannot take the focus
            component.$el.scrollIntoView({ block: "center" });
          }
        }
      });
    },
    passwordElement(name) {
      return name.endsWith("_confirm") ? "confirmPassword" : "newPassword";
    },
    // The focus of a press comes in the same task as its mouse down
    markPointerPress(event) {
      // A tap on Save must not stop the scroll to the refused field
      if (this.$refs.saveBar.contains(event.target)) {
        return;
      }
      this.pointerPress = true;
      setTimeout(() => {
        this.pointerPress = false;
      }, 0);
    },
    // The browser takes a field under the bar as visible and does not scroll to it.
    // A press must not scroll: the page would move before the release and the click would be lost
    keepFocusClear(event) {
      const bar = this.$refs.saveBar;
      if (this.pointerPress || !bar || bar.contains(event.target)) {
        return;
      }
      this.showAboveSaveBar(event.target);
    },
    showAboveSaveBar(field) {
      // The error text under the field needs about 4rem
      const bottom = field.getBoundingClientRect().bottom + 64;
      if (bottom <= this.$refs.saveBar.getBoundingClientRect().top) {
        return;
      }
      // Unlike the focus itself, this honours scroll-margin-bottom
      field.scrollIntoView({ block: "nearest" });
      // A field taller than the free space keeps its top in view
      if (field.getBoundingClientRect().top < 0) {
        field.scrollIntoView({ block: "start" });
      }
    },
    async configureModule() {
      // Without the configuration a save would write the default values
      if (!this.isConfigLoaded || !this.validateConfigureModule()) {
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );

      const data = {
        host: this.host,
        lets_encrypt: this.isLetsEncryptEnabled,
        nginx_preset: this.nginxPreset,
        document_root: this.documentRoot.replace(/^\/+|\/+$/g, ""),
        php_version: this.phpVersion,
        php_memory_limit: this.phpMemoryLimitMib + "M",
        php_upload_max_filesize: this.phpUploadMaxFilesizeMib + "M",
        php_max_execution_time: this.isExecutionTimeUnlimited
          ? 0
          : Number(this.phpMaxExecutionTime),
        php_timezone: this.phpTimezone,
        fpm_pm_max_children: Number(this.fpmPmMaxChildren),
        phpmyadmin_enabled: this.isPhpmyadminEnabled,
        db_name: this.dbName,
        db_user: this.dbUser,
        user_domain: this.isLdapEnabled ? this.userDomain : "",
        mail_from: this.mailFrom,
      };
      if (this.isDbPasswordActive) {
        data.db_password = this.dbPassword;
      }
      if (this.isAdminPasswordActive) {
        data.admin_password = this.adminPassword;
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
        return;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.getConfiguration();
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}

.mg-bottom-md {
  margin-bottom: $spacing-05;
}

.mg-top {
  margin-top: $spacing-07;
}

.maxwidth {
  max-width: 38rem;
}

.settings-form {
  margin-bottom: 0;
}

.settings-section {
  display: flex;
  gap: $spacing-09;
  margin-bottom: $spacing-07;
  padding: $spacing-07;
}

.section-intro {
  // Same width in every tile: a long title wraps instead of widening the column
  flex: 0 0 15rem;
  min-width: 0;
  overflow-wrap: break-word;
  hyphens: auto;

  h3 {
    margin-bottom: $spacing-03;
  }

  p {
    color: $text-02;
  }
}

.section-body {
  flex: 1 1 0;
  min-width: 0;
}

// File paths are long words
.custom-files {
  overflow-wrap: anywhere;
}

.password-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: $spacing-05;
}

// Sticky stops at its parent, so the bar is a direct child of the form
.save-bar {
  position: sticky;
  bottom: 0;
  // over the slider thumbs (3), under the tooltips (6000) and list menus (9100)
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-05;
  padding: $spacing-05 $spacing-07;
  background-color: $ui-02;
  border-top: 1px solid $ui-03;
}

.save-bar .save-error {
  flex: 1 1 20rem;
  max-width: none;
  // The notification style has a bottom margin of its own
  margin: 0;
}

// Carbon gives a notification 18rem at least: too wide for a phone
.settings-form ::v-deep .bx--inline-notification {
  min-width: 0;
}

.settings-form ::v-deep .password-meter {
  flex-wrap: wrap;
}

// Without it the browser sees a field under the bar as visible and does not scroll
.settings-form ::v-deep * {
  scroll-margin-bottom: 10rem;
}

// The bar is higher on a phone while the error shows
.settings-form.save-failed ::v-deep * {
  scroll-margin-bottom: 17rem;
}

.settings-form .save-bar ::v-deep * {
  scroll-margin-bottom: 0;
}

@media (max-width: 55.98rem) {
  .settings-section {
    gap: $spacing-07;
    padding: $spacing-06;
  }

  .section-intro {
    flex-basis: 10rem;
  }
}

@media (max-width: 41.98rem) {
  .settings-section {
    flex-direction: column;
    gap: $spacing-05;
    padding: $spacing-05;
  }

  .section-intro,
  .section-body {
    flex: none;
  }

  .save-bar {
    padding: $spacing-05;
  }
}
</style>
