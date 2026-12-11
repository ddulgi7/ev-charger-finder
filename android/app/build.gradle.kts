plugins {
    id("com.android.application")
}

android {
    namespace = "com.example.evcharger"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.evcharger"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }

    // 앱 화면 = 프로젝트의 web/ 폴더 (공개용 버전과 같은 파일)
    sourceSets["main"].assets.srcDirs("../../web")

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("androidx.webkit:webkit:1.12.1")
}
