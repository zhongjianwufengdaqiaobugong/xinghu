<template>
  <div class="growth-archive" v-loading="loading">
    <!-- 学生信息卡片 -->
    <el-card shadow="hover" class="info-card" v-if="studentInfo">
      <div class="student-header">
        <div class="student-avatar" v-if="studentInfo.photo_path">
          <el-image :src="studentInfo.photo_path" fit="cover" style="width:64px;height:64px;border-radius:16px" />
        </div>
        <div class="student-avatar" v-else :style="{ background: riskColor(studentInfo.current_risk_level) + '20', color: riskColor(studentInfo.current_risk_level) }">
          <el-icon :size="32"><User /></el-icon>
        </div>
        <div class="student-detail">
          <div class="student-name">
            {{ studentInfo.name }} <span class="student-code">{{ studentInfo.asset_code }}</span>
            <span v-if="profileData && profileData.gender" style="font-size:14px;color:#909399;margin-left:8px">{{ profileData.gender }}</span>
            <span v-if="profileData && profileData.age != null" style="font-size:14px;color:#909399;margin-left:4px">{{ profileData.age }}岁</span>
          </div>
          <div class="student-meta">
            {{ studentInfo.area_name }} · {{ studentInfo.room_name || studentInfo.room_number }}
            · 已评估 {{ studentInfo.assessment_count }} 次
          </div>
        </div>
        <div class="student-risk">
          <el-tag :type="levelType(studentInfo.current_risk_level)" size="large" effect="dark" round>
            {{ levelText(studentInfo.current_risk_level) }}
          </el-tag>
          <span v-if="studentInfo.is_manually_adjusted" style="font-size:13px;color:#e6a23c;margin-top:4px">手动调整</span>
          <el-button size="small" type="primary" plain style="margin-top:6px" @click="openAdjustDialog">调整等级</el-button>
        </div>
      </div>
      <!-- 趋势预警横幅 -->
      <div v-if="studentInfo.warning_dimensions && studentInfo.warning_dimensions.length > 0" class="warning-banner">
        <el-icon color="#e6a23c"><WarningFilled /></el-icon>
        <span>以下维度连续恶化：</span>
        <el-tag v-for="w in studentInfo.warning_dimensions" :key="w" type="warning" size="small" round style="margin-left:4px">
          {{ dimNameMap[w] || w }}
        </el-tag>
      </div>
    </el-card>

    <!-- 三标签结构 -->
    <el-tabs v-model="activeTab" type="border-card" style="margin-top:20px;border-radius:12px" v-if="studentInfo">

      <!-- Tab 1: 基本信息 -->
      <el-tab-pane label="基本信息" name="profile">
        <div style="display:flex;justify-content:flex-end;margin-bottom:12px">
          <el-button v-if="!editingProfile" type="primary" plain size="small" @click="editingProfile = true">
            <el-icon><Edit /></el-icon>编辑
          </el-button>
          <template v-else>
            <el-button size="small" @click="cancelEditProfile">取消</el-button>
            <el-button type="primary" size="small" :loading="savingProfile" @click="saveProfile">保存</el-button>
          </template>
        </div>

        <!-- 只读模式 -->
        <template v-if="!editingProfile">
          <div class="profile-section-title">个人信息</div>
          <el-descriptions :column="3" border>
            <el-descriptions-item label="性别">{{ profileData?.gender || '-' }}</el-descriptions-item>
            <el-descriptions-item label="出生日期">{{ profileData?.birth_date || '-' }}<span v-if="profileData?.age != null" style="margin-left:8px;color:#909399">({{ profileData.age }}岁)</span></el-descriptions-item>
            <el-descriptions-item label="身高">{{ profileData?.height || '-' }}</el-descriptions-item>
            <el-descriptions-item label="性格特征">{{ profileData?.personality || '-' }}</el-descriptions-item>
            <el-descriptions-item label="兴趣爱好">{{ profileData?.hobbies || '-' }}</el-descriptions-item>
            <el-descriptions-item label="理想/愿望">{{ profileData?.dream || '-' }}</el-descriptions-item>
            <el-descriptions-item label="健康状况" :span="3">{{ profileData?.health_condition || '-' }}</el-descriptions-item>
          </el-descriptions>

          <div class="profile-section-title">学习情况</div>
          <el-descriptions :column="3" border>
            <el-descriptions-item label="年级">{{ profileData?.grade || '-' }}</el-descriptions-item>
            <el-descriptions-item label="学校名称">{{ profileData?.school_name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="是否在读">{{ profileData?.is_enrolled || '-' }}</el-descriptions-item>
            <el-descriptions-item label="喜欢/擅长学科">{{ profileData?.favorite_subjects || '-' }}</el-descriptions-item>
            <el-descriptions-item label="薄弱学科">{{ profileData?.weak_subjects || '-' }}</el-descriptions-item>
            <el-descriptions-item label="学习成绩">{{ profileData?.academic_performance || '-' }}</el-descriptions-item>
          </el-descriptions>

          <div class="profile-section-title">家庭与联系</div>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="家庭成员">{{ profileData?.family_members || '-' }}</el-descriptions-item>
            <el-descriptions-item label="联系人信息">{{ profileData?.contact_info || '-' }}</el-descriptions-item>
            <el-descriptions-item label="户籍/居住地" :span="2">{{ profileData?.residence || '-' }}</el-descriptions-item>
          </el-descriptions>

          <div class="profile-section-title">资助信息</div>
          <el-descriptions :column="3" border>
            <el-descriptions-item label="首次资助时间">{{ profileData?.first_aid_date || '-' }}</el-descriptions-item>
            <el-descriptions-item label="资助年限">{{ profileData?.aid_years || '-' }}</el-descriptions-item>
            <el-descriptions-item label="资助状态">{{ profileData?.aid_status || '-' }}</el-descriptions-item>
          </el-descriptions>

          <div class="profile-section-title">特殊需求</div>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="特殊需求/备注">{{ profileData?.special_needs || '-' }}</el-descriptions-item>
          </el-descriptions>
        </template>

        <!-- 编辑模式 -->
        <el-form v-else :model="profileForm" label-width="100px" class="profile-form">
          <div class="profile-section-title">个人信息</div>
          <el-row :gutter="20">
            <el-col :span="8"><el-form-item label="性别"><el-input v-model="profileForm.gender" placeholder="如：男" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="出生日期"><el-date-picker v-model="profileForm.birth_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width:100%" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="身高"><el-input v-model="profileForm.height" placeholder="如：145cm" /></el-form-item></el-col>
            <el-col :span="12"><el-form-item label="性格特征"><el-input v-model="profileForm.personality" placeholder="如：活泼开朗、阳光" /></el-form-item></el-col>
            <el-col :span="12"><el-form-item label="兴趣爱好"><el-input v-model="profileForm.hobbies" placeholder="如：喜欢画画、打篮球" /></el-form-item></el-col>
            <el-col :span="12"><el-form-item label="理想/愿望"><el-input v-model="profileForm.dream" placeholder="如：想当老师" /></el-form-item></el-col>
            <el-col :span="12"><el-form-item label="健康状况"><el-input v-model="profileForm.health_condition" placeholder="如：近视、健康" /></el-form-item></el-col>
          </el-row>
          <div class="profile-section-title">学习情况</div>
          <el-row :gutter="20">
            <el-col :span="8"><el-form-item label="年级"><el-input v-model="profileForm.grade" placeholder="如：小学五年级" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="学校名称"><el-input v-model="profileForm.school_name" placeholder="如：XX小学" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="是否在读"><el-input v-model="profileForm.is_enrolled" placeholder="如：在读" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="喜欢/擅长学科"><el-input v-model="profileForm.favorite_subjects" placeholder="如：语文、历史" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="薄弱学科"><el-input v-model="profileForm.weak_subjects" placeholder="如：数学" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="学习成绩"><el-input v-model="profileForm.academic_performance" placeholder="如：中等偏上" /></el-form-item></el-col>
          </el-row>
          <div class="profile-section-title">家庭与联系</div>
          <el-row :gutter="20">
            <el-col :span="12"><el-form-item label="家庭成员"><el-input v-model="profileForm.family_members" type="textarea" :rows="2" placeholder="如：父母+姐弟三人" /></el-form-item></el-col>
            <el-col :span="12"><el-form-item label="联系人信息"><el-input v-model="profileForm.contact_info" type="textarea" :rows="2" placeholder="电话/微信" /></el-form-item></el-col>
            <el-col :span="24"><el-form-item label="户籍/居住地"><el-input v-model="profileForm.residence" placeholder="如：广东省广州市XX区XX社区" /></el-form-item></el-col>
          </el-row>
          <div class="profile-section-title">资助信息</div>
          <el-row :gutter="20">
            <el-col :span="8"><el-form-item label="首次资助时间"><el-date-picker v-model="profileForm.first_aid_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width:100%" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="资助年限"><el-input v-model="profileForm.aid_years" placeholder="如：3年" /></el-form-item></el-col>
            <el-col :span="8"><el-form-item label="资助状态"><el-input v-model="profileForm.aid_status" placeholder="如：资助中" /></el-form-item></el-col>
          </el-row>
          <div class="profile-section-title">特殊需求</div>
          <el-row :gutter="20">
            <el-col :span="24"><el-form-item label="特殊需求/备注"><el-input v-model="profileForm.special_needs" type="textarea" :rows="2" placeholder="如：需要眼镜、缺文具等" /></el-form-item></el-col>
          </el-row>
        </el-form>
      </el-tab-pane>

      <!-- Tab 2: 家访记录 -->
      <el-tab-pane label="家访记录" name="family">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
          <span style="color:#909399;font-size:15px">共 {{ familyBgs.length }} 条家访记录</span>
          <el-button type="primary" plain size="small" @click="openBgDialog()">
            <el-icon><Plus /></el-icon>新增家访记录
          </el-button>
        </div>

        <el-timeline v-if="familyBgs.length > 0">
          <el-timeline-item v-for="bg in familyBgs" :key="bg.id" :timestamp="bg.visit_date || formatDate(bg.created_at)" placement="top">
            <el-card shadow="hover" class="bg-card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start">
                <div style="flex:1">
                  <div class="bg-meta">记录人: {{ bg.recorder_name }}</div>
                  <div class="bg-summary">
                    <span v-if="bg.cat_family_living"><b>家庭与生活:</b> {{ bg.cat_family_living }}</span>
                    <span v-if="bg.cat_economy"><b>经济与就业:</b> {{ bg.cat_economy }}</span>
                    <span v-if="bg.cat_health_safety"><b>健康与安全:</b> {{ bg.cat_health_safety }}</span>
                    <span v-if="bg.cat_education_support"><b>教育与支持:</b> {{ bg.cat_education_support }}</span>
                  </div>
                  <div v-if="bg.raw_observation" class="bg-raw-obs">
                    <b>现场观察:</b> {{ bg.raw_observation.length > 80 ? bg.raw_observation.slice(0, 80) + '...' : bg.raw_observation }}
                  </div>
                </div>
                <div style="display:flex;gap:6px;flex-shrink:0">
                  <el-button size="small" text type="primary" @click="viewBgDetail(bg)">详情</el-button>
                  <el-button size="small" text type="warning" @click="openBgDialog(bg)">编辑</el-button>
                </div>
              </div>
            </el-card>
          </el-timeline-item>
        </el-timeline>
        <div v-else style="text-align:center;padding:60px 0;color:#c0c4cc">
          <el-icon :size="48" color="#dcdfe6"><Document /></el-icon>
          <p style="margin-top:12px;font-size:14px">暂无家访记录</p>
        </div>

        <!-- 家访记录新增/编辑弹窗 -->
        <el-dialog v-model="showBgDialog" :title="editingBg ? '编辑家访记录' : '新增家访记录'" width="700px" destroy-on-close>
          <el-form :model="bgForm" label-width="100px">
            <el-row :gutter="20">
              <el-col :span="12">
                <el-form-item label="记录人" required><el-input v-model="bgForm.recorder_name" placeholder="填写记录人姓名" :disabled="!!editingBg" /></el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="家访日期"><el-date-picker v-model="bgForm.visit_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width:100%" /></el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="家庭与生活"><el-input v-model="bgForm.cat_family_living" type="textarea" :rows="3" placeholder="家庭结构、照顾者、兄弟姐妹、住房情况等" /></el-form-item>
            <el-form-item label="经济与就业"><el-input v-model="bgForm.cat_economy" type="textarea" :rows="3" placeholder="经济状况、父母职业、主要困难等" /></el-form-item>
            <el-form-item label="健康与安全"><el-input v-model="bgForm.cat_health_safety" type="textarea" :rows="3" placeholder="重大疾病/残障、突发变故等" /></el-form-item>
            <el-form-item label="教育与支持"><el-input v-model="bgForm.cat_education_support" type="textarea" :rows="3" placeholder="家庭教育水平、家庭支持（奖状、邻里互助等）" /></el-form-item>
          </el-form>
          <template #footer>
            <el-button @click="showBgDialog = false">取消</el-button>
            <el-button type="primary" :loading="savingBg" @click="saveBg">保存</el-button>
          </template>
        </el-dialog>

        <!-- 家访记录详情抽屉 -->
        <el-drawer v-model="showBgDetail" title="家访记录详情" size="500px">
          <template v-if="detailBg">
            <el-descriptions :column="1" border>
              <el-descriptions-item label="家访日期">{{ detailBg.visit_date || '-' }}</el-descriptions-item>
              <el-descriptions-item label="记录人">{{ detailBg.recorder_name }}</el-descriptions-item>
              <el-descriptions-item label="家庭与生活">{{ detailBg.cat_family_living || '-' }}</el-descriptions-item>
              <el-descriptions-item label="经济与就业">{{ detailBg.cat_economy || '-' }}</el-descriptions-item>
              <el-descriptions-item label="健康与安全">{{ detailBg.cat_health_safety || '-' }}</el-descriptions-item>
              <el-descriptions-item label="教育与支持">{{ detailBg.cat_education_support || '-' }}</el-descriptions-item>
            </el-descriptions>
            <div v-if="detailBg.raw_observation" style="margin-top:16px;padding:12px;background:#f5f7fa;border-radius:8px">
              <div style="font-weight:600;font-size:15px;color:#303133;margin-bottom:6px">狮友现场观察（原始记录）</div>
              <div style="font-size:15px;color:#606266;line-height:1.8;white-space:pre-wrap">{{ detailBg.raw_observation }}</div>
            </div>
          </template>
        </el-drawer>
      </el-tab-pane>

      <!-- Tab 3: 评估档案 -->
      <el-tab-pane label="评估档案" name="assessment">
        <template v-if="history.length > 0">
          <el-row :gutter="20">
            <!-- 左侧：得分趋势 -->
            <el-col :span="14">
              <el-card shadow="hover" class="trend-card">
                <template #header><span style="font-weight:600">评估得分趋势</span></template>
                <div class="trend-chart">
                  <div class="chart-row chart-header-row">
                    <span class="chart-label">日期</span>
                    <span class="chart-val">安全分</span>
                    <span class="chart-val">韧性分</span>
                    <span class="chart-val">综合分</span>
                    <span class="chart-val">等级</span>
                  </div>
                  <div v-for="(r, idx) in historyReversed" :key="r.id" class="chart-row" :class="{ 'chart-row-alt': idx % 2 === 0 }">
                    <span class="chart-label">{{ formatDate(r.created_at) }}</span>
                    <span class="chart-val" style="font-weight:600">{{ r.risk_total_score }}</span>
                    <span class="chart-val" style="font-weight:600">{{ r.protective_total_score }}</span>
                    <span class="chart-val" :style="{ color: barColor(r.composite_score), fontWeight: 600 }">{{ r.composite_score }}</span>
                    <span class="chart-val">
                      <el-tag :type="levelType(r.auto_risk_level)" size="small" round>{{ levelText(r.auto_risk_level) }}</el-tag>
                    </span>
                  </div>
                </div>
                <!-- 可视化条形对比 -->
                <div class="bar-chart" v-if="history.length > 0">
                  <div class="bar-title">最近评估各维度得分</div>
                  <div class="bar-group-label" style="margin-top:8px">风险因素</div>
                  <div class="bar-group-desc">反映孩子成长中的潜在风险。分数越高、条形越长，说明风险越低、状况越好。</div>
                  <template v-for="(score, code) in latestDimScores" :key="'r'+code">
                    <div v-if="dimCategoryMap[code] === 'risk'" class="bar-row">
                      <span class="bar-label">{{ dimDisplayName(code) }}</span>
                      <div class="bar-track">
                        <div class="bar-fill" :style="{ width: score + '%', background: barColor(score) }"></div>
                      </div>
                      <span class="bar-score">{{ Math.round(score) }}</span>
                    </div>
                  </template>
                  <div class="bar-group-label" style="margin-top:12px">韧性因素</div>
                  <div class="bar-group-desc">反映孩子应对困难、健康成长的积极资源。分数越高、条形越长，说明支撑力量越充足。</div>
                  <template v-for="(score, code) in latestDimScores" :key="'p'+code">
                    <div v-if="dimCategoryMap[code] === 'protective'" class="bar-row">
                      <span class="bar-label">{{ dimDisplayName(code) }}</span>
                      <div class="bar-track">
                        <div class="bar-fill" :style="{ width: score + '%', background: barColor(score) }"></div>
                      </div>
                      <span class="bar-score">{{ Math.round(score) }}</span>
                    </div>
                  </template>
                  <div class="bar-group-formula">综合安全分 =（安全分 + 韧性分）÷ 2，所有维度分数越高、条形越长，代表情况越好。</div>
                </div>
              </el-card>
            </el-col>

            <!-- 右侧：评估时间线 + 调整记录 -->
            <el-col :span="10">
              <el-card shadow="hover" class="timeline-card">
                <template #header><span style="font-weight:600">评估记录时间线</span></template>
                <el-timeline>
                  <el-timeline-item v-for="r in history" :key="r.id"
                    :type="levelType(r.auto_risk_level)" :timestamp="formatDate(r.created_at)" placement="top">
                    <div class="timeline-content">
                      <div class="timeline-title">
                        {{ r.assessment_type === 'home_visit' ? '家访评估' : '独立评估' }}
                        <el-tag :type="levelType(r.auto_risk_level)" size="small" round style="margin-left:6px">{{ levelText(r.auto_risk_level) }}</el-tag>
                        <el-tag v-if="r.answered_count && r.total_items && r.answered_count < r.total_items"
                          type="info" size="small" round style="margin-left:4px">
                          部分作答 {{ r.answered_count }}/{{ r.total_items }}
                        </el-tag>
                      </div>
                      <div class="timeline-meta">
                        评估人: {{ r.assessor_name }} ({{ r.assessor_role === 'admin' ? '管理员' : '狮友' }})
                      </div>
                      <div class="timeline-scores">
                        安全 <b>{{ r.risk_total_score }}</b> ·
                        韧性 <b>{{ r.protective_total_score }}</b> ·
                        综合 <b>{{ r.composite_score }}</b>
                      </div>
                      <div v-if="r.ai_suggestion" class="timeline-ai">
                        <div class="ai-label"><el-icon><MagicStick /></el-icon> AI 干预建议</div>
                        <div class="ai-content">{{ r.ai_suggestion }}</div>
                      </div>
                    </div>
                  </el-timeline-item>
                </el-timeline>
              </el-card>

              <!-- 等级调整记录 -->
              <el-card shadow="hover" class="adjust-card" style="margin-top:20px" v-if="adjustments.length > 0">
                <template #header><span style="font-weight:600">风险等级调整记录</span></template>
                <div v-for="adj in adjustments" :key="adj.created_at" class="adjust-item">
                  <div class="adjust-change">
                    <el-tag :type="levelType(adj.old_level)" size="small" round>{{ levelText(adj.old_level) }}</el-tag>
                    <el-icon><Right /></el-icon>
                    <el-tag :type="levelType(adj.new_level)" size="small" round>{{ levelText(adj.new_level) }}</el-tag>
                  </div>
                  <div class="adjust-meta">
                    {{ adj.adjusted_by }} · {{ formatDate(adj.created_at) }}
                  </div>
                  <div class="adjust-reason">{{ adj.reason }}</div>
                </div>
              </el-card>
            </el-col>
          </el-row>
        </template>

        <!-- 无评估记录 -->
        <div v-else style="text-align:center;padding:60px 0">
          <el-icon :size="56" color="#dcdfe6"><DocumentDelete /></el-icon>
          <p style="font-size:16px;font-weight:600;color:#909399;margin:16px 0 6px">暂无评估记录</p>
          <p style="font-size:15px;color:#c0c4cc">该学生尚未进行过风险/韧性因素评估</p>
        </div>
      </el-tab-pane>

      <!-- Tab 4: 成长照片 -->
      <el-tab-pane label="成长照片" name="photos">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
          <span style="color:#909399;font-size:15px">共 {{ photos.length }} 张照片</span>
          <el-upload :action="`${apiBase}/profile/${oc}/students/${assetId}/photos`" :headers="uploadHeaders" :data="photoUploadData" :show-file-list="false" :on-success="onPhotoUploaded" :before-upload="beforePhotoUpload" accept="image/*">
            <el-button type="primary" plain size="small"><el-icon><Plus /></el-icon>上传照片</el-button>
          </el-upload>
        </div>
        <template v-if="photos.length > 0">
          <div v-if="childPhotos.length > 0" style="margin-bottom:20px">
            <div style="font-size:14px;font-weight:600;color:#303133;margin-bottom:10px">孩子近照</div>
            <div class="photo-timeline">
              <div v-for="p in childPhotos" :key="p.id" class="photo-item">
                <div class="photo-date">{{ p.taken_date || formatDate(p.created_at) }}</div>
                <el-image :src="p.photo_path" fit="cover" class="photo-img" :preview-src-list="childPreviewList" :initial-index="childPhotos.indexOf(p)" />
                <div class="photo-meta">
                  <span>{{ p.uploader_name }}</span>
                  <span v-if="p.notes" style="color:#909399;margin-left:8px">{{ p.notes }}</span>
                </div>
              </div>
            </div>
          </div>
          <div v-if="envPhotos.length > 0">
            <div style="font-size:14px;font-weight:600;color:#303133;margin-bottom:10px">居住环境</div>
            <div class="photo-timeline">
              <div v-for="p in envPhotos" :key="p.id" class="photo-item">
                <div class="photo-date">{{ p.taken_date || formatDate(p.created_at) }}</div>
                <el-image :src="p.photo_path" fit="cover" class="photo-img" :preview-src-list="envPreviewList" :initial-index="envPhotos.indexOf(p)" />
                <div class="photo-meta">
                  <span>{{ p.uploader_name }}</span>
                  <span v-if="p.notes" style="color:#909399;margin-left:8px">{{ p.notes }}</span>
                </div>
              </div>
            </div>
          </div>
        </template>
        <div v-else style="text-align:center;padding:60px 0;color:#c0c4cc">
          <el-icon :size="48" color="#dcdfe6"><Picture /></el-icon>
          <p style="margin-top:12px;font-size:14px">暂无成长照片</p>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 等级调整决策弹窗 -->
    <el-dialog v-model="showAdjustDialog" title="调整风险等级" width="700px" destroy-on-close>
      <div v-loading="adjustLoading">
        <template v-if="adjustCtx">
          <!-- 当前状态 -->
          <div style="margin-bottom:16px">
            <span style="font-weight:600">当前等级: </span>
            <el-tag :type="levelType(adjustCtx.current_level)" effect="dark" round>{{ levelText(adjustCtx.current_level) }}</el-tag>
            <span style="margin-left:12px">自动评估等级: </span>
            <el-tag :type="levelType(adjustCtx.auto_level)" round>{{ levelText(adjustCtx.auto_level) }}</el-tag>
            <span style="margin-left:12px">综合分: <b>{{ adjustCtx.composite_score }}</b></span>
          </div>

          <!-- 趋势预警 -->
          <div v-if="adjustCtx.warning_dimensions && adjustCtx.warning_dimensions.length > 0" class="warning-banner" style="margin-bottom:16px">
            <el-icon color="#e6a23c"><WarningFilled /></el-icon>
            <span>连续恶化维度：</span>
            <el-tag v-for="w in adjustCtx.warning_dimensions" :key="w" type="warning" size="small" round style="margin-left:4px">{{ dimNameMap[w] || w }}</el-tag>
          </div>

          <!-- 综合分趋势 -->
          <div v-if="adjustCtx.score_trend && adjustCtx.score_trend.length > 0" style="margin-bottom:16px">
            <div style="font-weight:600;margin-bottom:8px">近期综合分趋势</div>
            <div v-for="(t, i) in adjustCtx.score_trend" :key="i" style="font-size:15px;color:#606266;margin-bottom:4px">
              {{ formatDate(t.date) }}: 综合分 <b>{{ t.composite }}</b>
              <el-tag :type="levelType(t.risk_level)" size="small" round style="margin-left:4px">{{ levelText(t.risk_level) }}</el-tag>
            </div>
          </div>

          <!-- 家访记录摘要 -->
          <div v-if="Object.keys(adjustCtx.family_summary || {}).length > 0" style="margin-bottom:16px">
            <div style="font-weight:600;margin-bottom:8px">家访记录</div>
            <div style="font-size:15px;color:#606266;background:#fafafa;padding:10px 14px;border-radius:8px">
              <div v-for="(v, k) in adjustCtx.family_summary" :key="k" style="margin-bottom:4px">
                <b>{{ familyFieldName(k) }}:</b> {{ v }}
              </div>
            </div>
          </div>

          <!-- AI建议 -->
          <div v-if="adjustCtx.latest_ai_suggestion" style="margin-bottom:16px">
            <div style="font-weight:600;margin-bottom:8px"><el-icon><MagicStick /></el-icon> 最新 AI 建议</div>
            <div class="ai-content">{{ adjustCtx.latest_ai_suggestion }}</div>
          </div>

          <!-- 调整表单 -->
          <el-divider />
          <el-form :model="adjustForm" label-width="80px">
            <el-form-item label="新等级" required>
              <el-radio-group v-model="adjustForm.new_level">
                <el-radio-button value="low">低风险</el-radio-button>
                <el-radio-button value="medium">中风险</el-radio-button>
                <el-radio-button value="high">高风险</el-radio-button>
                <el-radio-button value="critical">极高</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="调整理由" required>
              <el-input v-model="adjustForm.reason" type="textarea" :rows="3" placeholder="请说明调整理由" />
            </el-form-item>
          </el-form>
        </template>
      </div>
      <template #footer>
        <el-button @click="showAdjustDialog = false">取消</el-button>
        <el-button type="primary" :loading="adjustSaving" @click="submitAdjust" :disabled="!adjustForm.new_level || !adjustForm.reason.trim()">确认调整</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const route = useRoute()
const userStore = useUserStore()
const oc = userStore.orgCode
const assetId = route.params.assetId

const loading = ref(false)
const activeTab = ref('profile')
const studentInfo = ref(null)
const history = ref([])
const adjustments = ref([])

// Photos
const photos = ref([])
const apiBase = '/api'
const uploadHeaders = computed(() => {
  const token = localStorage.getItem('token')
  return token ? { Authorization: `Bearer ${token}` } : {}
})
const photoUploadData = reactive({ uploader_name: '', taken_date: '' })
const childPhotos = computed(() => photos.value.filter(p => (p.photo_type || 'child') === 'child'))
const envPhotos = computed(() => photos.value.filter(p => p.photo_type === 'environment'))
const childPreviewList = computed(() => childPhotos.value.map(p => p.photo_path))
const envPreviewList = computed(() => envPhotos.value.map(p => p.photo_path))

// Adjust dialog
const showAdjustDialog = ref(false)
const adjustLoading = ref(false)
const adjustSaving = ref(false)
const adjustCtx = ref(null)
const adjustForm = reactive({ new_level: '', reason: '' })

// Profile
const profileData = ref(null)
const editingProfile = ref(false)
const savingProfile = ref(false)
const profileForm = reactive({
  gender: '', birth_date: '', height: '', hobbies: '', personality: '',
  dream: '', health_condition: '',
  grade: '', school_name: '', is_enrolled: '',
  favorite_subjects: '', weak_subjects: '', academic_performance: '',
  residence: '', contact_info: '', family_members: '',
  first_aid_date: '', aid_years: '', aid_status: '',
  special_needs: '',
})

// Family backgrounds
const familyBgs = ref([])
const showBgDialog = ref(false)
const editingBg = ref(null)
const savingBg = ref(false)
const bgForm = reactive({
  recorder_name: '', visit_date: '',
  cat_family_living: '', cat_economy: '',
  cat_health_safety: '', cat_education_support: '',
})
const showBgDetail = ref(false)
const detailBg = ref(null)

// Assessment
const historyReversed = computed(() => [...history.value].reverse())
const latestDimScores = computed(() => {
  if (history.value.length === 0) return {}
  return history.value[0].dimension_scores || {}
})
const dimNameMap = ref({})
const dimCategoryMap = ref({})

// 风险维度改为正面名称展示
const riskPositiveNames = {
  family_environment: '家庭环境',
  academic: '学业状况',
  behavior: '行为表现',
  mental_health: '心理健康',
  peer: '同伴关系',
  economic: '经济状况',
}
function dimDisplayName(code) {
  if (dimCategoryMap.value[code] === 'risk' && riskPositiveNames[code]) {
    return riskPositiveNames[code]
  }
  return dimNameMap.value[code] || code
}
function barColor(score) {
  if (score >= 70) return '#67c23a'
  if (score >= 40) return '#e6a23c'
  return '#f56c6c'
}

function levelType(level) {
  return { low: 'success', medium: 'warning', high: 'danger', critical: 'danger' }[level] || 'info'
}
function levelText(level) {
  return { low: '低风险', medium: '中风险', high: '高风险', critical: '极高', unknown: '未评估' }[level] || '未知'
}
function riskColor(level) {
  return { low: '#67c23a', medium: '#e6a23c', high: '#f56c6c', critical: '#c62828' }[level] || '#909399'
}
function formatDate(iso) {
  if (!iso) return '-'
  return iso.slice(0, 10)
}

// ===== 数据加载 =====

async function loadArchive() {
  loading.value = true
  try {
    const data = await api.get(`/assessment/${oc}/students/${assetId}/growth-archive`)
    studentInfo.value = data.student_info
    history.value = data.assessment_history || []
    adjustments.value = data.adjustments || []

    // profile 从 student_info.profile 取得
    if (data.student_info?.profile) {
      profileData.value = data.student_info.profile
    }

    // 加载维度信息用于条形图标签
    try {
      const dims = await api.get(`/assessment/${oc}/dimensions`)
      dims.forEach(d => {
        dimNameMap.value[d.code] = d.name
        dimCategoryMap.value[d.code] = d.category
      })
    } catch (e) { /* 非关键数据 */ }
  } finally { loading.value = false }
}

async function loadProfile() {
  try {
    const data = await api.get(`/profile/${oc}/students/${assetId}/profile`)
    profileData.value = data
  } catch (e) { /* 可能尚未创建 */ }
}

async function loadFamilyBgs() {
  try {
    const data = await api.get(`/profile/${oc}/students/${assetId}/family-backgrounds`)
    familyBgs.value = data.records || []
  } catch (e) { /* ignore */ }
}

// ===== Photos =====

async function loadPhotos() {
  try {
    const data = await api.get(`/profile/${oc}/students/${assetId}/photos`)
    photos.value = data.photos || data || []
  } catch (e) { /* ignore */ }
}

function beforePhotoUpload(file) {
  const isImage = file.type.startsWith('image/')
  if (!isImage) { ElMessage.error('只能上传图片文件'); return false }
  if (file.size > 10 * 1024 * 1024) { ElMessage.error('图片不能超过10MB'); return false }
  // 用当前管理员名称作为上传人
  const userInfo = JSON.parse(localStorage.getItem('userInfo') || '{}')
  photoUploadData.uploader_name = userInfo.username || '管理员'
  photoUploadData.taken_date = new Date().toISOString().slice(0, 10)
  return true
}

function onPhotoUploaded(resp) {
  if (resp && resp.id) {
    ElMessage.success('照片上传成功')
    loadPhotos()
  } else {
    ElMessage.error('上传失败')
  }
}

// ===== Adjust Risk Level Dialog =====

async function openAdjustDialog() {
  showAdjustDialog.value = true
  adjustLoading.value = true
  adjustCtx.value = null
  adjustForm.new_level = ''
  adjustForm.reason = ''
  try {
    const data = await api.get(`/assessment/${oc}/students/${assetId}/adjustment-context`)
    adjustCtx.value = data
    adjustForm.new_level = data.current_level || ''
  } catch (e) {
    ElMessage.error('获取决策上下文失败')
    showAdjustDialog.value = false
  } finally {
    adjustLoading.value = false
  }
}

async function submitAdjust() {
  if (!adjustForm.new_level || !adjustForm.reason.trim()) return
  adjustSaving.value = true
  try {
    await api.put(`/assessment/${oc}/students/${assetId}/risk-level`, {
      new_level: adjustForm.new_level, reason: adjustForm.reason.trim()
    })
    ElMessage.success('风险等级已调整')
    showAdjustDialog.value = false
    loadArchive()
  } catch (e) {
    ElMessage.error('调整失败')
  } finally {
    adjustSaving.value = false
  }
}

function familyFieldName(k) {
  const map = { cat_family_living: '家庭与生活', cat_economy: '经济与就业', cat_health_safety: '健康与安全', cat_education_support: '教育与支持' }
  return map[k] || k
}

// ===== Profile 编辑 =====

function cancelEditProfile() {
  editingProfile.value = false
  fillProfileForm()
}

function fillProfileForm() {
  const p = profileData.value || {}
  const fields = ['gender', 'birth_date', 'height', 'hobbies', 'personality',
    'dream', 'health_condition',
    'grade', 'school_name', 'is_enrolled',
    'favorite_subjects', 'weak_subjects', 'academic_performance',
    'residence', 'contact_info', 'family_members',
    'first_aid_date', 'aid_years', 'aid_status',
    'special_needs']
  fields.forEach(f => { profileForm[f] = p[f] || '' })
}

async function saveProfile() {
  savingProfile.value = true
  try {
    const payload = { ...profileForm }
    // 清除空字符串为null
    Object.keys(payload).forEach(k => { if (payload[k] === '') payload[k] = null })
    const data = await api.put(`/profile/${oc}/students/${assetId}/profile`, payload)
    profileData.value = data
    editingProfile.value = false
    ElMessage.success('基本信息已保存')
  } catch (e) {
    ElMessage.error('保存失败')
  } finally {
    savingProfile.value = false
  }
}

// ===== Family Background =====

function openBgDialog(bg = null) {
  editingBg.value = bg
  if (bg) {
    const fields = ['visit_date', 'cat_family_living', 'cat_economy',
      'cat_health_safety', 'cat_education_support']
    bgForm.recorder_name = bg.recorder_name
    fields.forEach(f => { bgForm[f] = bg[f] || '' })
  } else {
    Object.keys(bgForm).forEach(k => { bgForm[k] = '' })
  }
  showBgDialog.value = true
}

function viewBgDetail(bg) {
  detailBg.value = bg
  showBgDetail.value = true
}

async function saveBg() {
  if (!editingBg.value && !bgForm.recorder_name.trim()) {
    ElMessage.warning('请填写记录人姓名')
    return
  }
  savingBg.value = true
  try {
    const payload = { ...bgForm }
    Object.keys(payload).forEach(k => { if (payload[k] === '') payload[k] = null })
    if (editingBg.value) {
      const { recorder_name, ...updateData } = payload
      await api.put(`/profile/${oc}/students/${assetId}/family-backgrounds/${editingBg.value.id}`, updateData)
      ElMessage.success('家访记录已更新')
    } else {
      await api.post(`/profile/${oc}/students/${assetId}/family-backgrounds`, payload)
      ElMessage.success('家访记录已添加')
    }
    showBgDialog.value = false
    loadFamilyBgs()
  } catch (e) {
    ElMessage.error('保存失败')
  } finally {
    savingBg.value = false
  }
}

onMounted(async () => {
  await loadArchive()
  await loadProfile()
  fillProfileForm()
  loadFamilyBgs()
  loadPhotos()
})
</script>

<style scoped>
.info-card { border-radius: 12px; }
.student-header { display: flex; align-items: center; gap: 16px; }
.student-avatar { width: 64px; height: 64px; border-radius: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; overflow: hidden; }
.student-detail { flex: 1; }
.student-name { font-size: 20px; font-weight: 700; color: #303133; }
.student-code { font-size:15px; color: #909399; font-weight: 400; margin-left: 8px; }
.student-meta { font-size:15px; color: #909399; margin-top: 4px; }
.student-risk { display: flex; flex-direction: column; align-items: center; }

.profile-form { max-width: 900px; }
.profile-section-title { font-size: 14px; font-weight: 600; color: #303133; margin: 16px 0 10px; padding-left: 10px; border-left: 3px solid #409eff; }
.profile-section-title:first-child { margin-top: 0; }

.trend-card, .timeline-card, .adjust-card { border-radius: 12px; }

/* 趋势表格 */
.chart-row { display: flex; align-items: center; padding: 8px 12px; border-radius: 6px; }
.chart-header-row { font-weight: 600; color: #606266; font-size:15px; border-bottom: 1px solid #ebeef5; }
.chart-row-alt { background: #fafafa; }
.chart-label { flex: 1.5; font-size:15px; color: #606266; }
.chart-val { flex: 1; text-align: center; font-size:15px; }

/* 条形图 */
.bar-chart { margin-top: 20px; padding-top: 16px; border-top: 1px solid #ebeef5; }
.bar-title { font-size:15px; font-weight: 600; color: #606266; margin-bottom: 12px; }
.bar-row { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.bar-label { width: 80px; font-size:14px; color: #606266; text-align: right; flex-shrink: 0; }
.bar-track { flex: 1; height: 16px; background: #f5f7fa; border-radius: 8px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 8px; transition: width 0.5s ease; min-width: 2px; }
.bar-score { width: 36px; font-size:14px; font-weight: 600; color: #303133; text-align: right; flex-shrink: 0; }
.bar-group-label { font-size:14px; font-weight: 600; color: #909399; padding-bottom: 2px; }
.bar-group-desc { font-size: 13px; color: #b0b0b0; padding-bottom: 6px; line-height: 1.5; }
.bar-group-formula { font-size: 13px; color: #909399; margin-top: 12px; padding-top: 8px; border-top: 1px dashed #e4e7ed; line-height: 1.5; }

/* 时间线 */
.timeline-content { padding: 4px 0; }
.timeline-title { font-weight: 600; color: #303133; font-size: 14px; }
.timeline-meta { font-size:14px; color: #909399; margin-top: 4px; }
.timeline-scores { font-size:15px; color: #606266; margin-top: 4px; }

/* 调整记录 */
.adjust-item { padding: 10px 0; border-bottom: 1px solid #f0f0f0; }
.adjust-item:last-child { border-bottom: none; }
.adjust-change { display: flex; align-items: center; gap: 8px; }
.adjust-meta { font-size:14px; color: #909399; margin-top: 4px; }
.adjust-reason { font-size:15px; color: #606266; margin-top: 4px; background: #fafafa; padding: 6px 10px; border-radius: 6px; }

/* 家访记录卡片 */
.bg-card { border-radius: 8px; }
.bg-meta { font-size:14px; color: #909399; margin-bottom: 6px; }
.bg-summary { display: flex; flex-wrap: wrap; gap: 12px; font-size:15px; color: #606266; }
.bg-summary b { color: #303133; margin-right: 4px; }
.bg-raw-obs { font-size:14px; color: #909399; margin-top: 6px; font-style: italic; }

/* 趋势预警横幅 */
.warning-banner { display: flex; align-items: center; gap: 6px; padding: 10px 16px; margin-top: 12px; background: #fdf6ec; border-radius: 8px; font-size:15px; color: #e6a23c; }

/* AI 建议 */
.timeline-ai { margin-top: 8px; }
.ai-label { font-size:14px; font-weight: 600; color: #409eff; margin-bottom: 4px; display: flex; align-items: center; gap: 4px; }
.ai-content { font-size:15px; color: #606266; background: #f0f7ff; padding: 10px 14px; border-radius: 8px; white-space: pre-wrap; line-height: 1.6; }

/* 成长照片 */
.photo-timeline { display: flex; flex-wrap: wrap; gap: 20px; }
.photo-item { text-align: center; }
.photo-date { font-size:14px; color: #909399; margin-bottom: 6px; font-weight: 600; }
.photo-img { width: 160px; height: 160px; border-radius: 10px; cursor: pointer; }
.photo-meta { font-size: 13px; color: #909399; margin-top: 4px; }
</style>
