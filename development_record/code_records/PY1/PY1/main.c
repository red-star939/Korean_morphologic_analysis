#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>
#include <dirent.h>

#define MAX_FILES 100
#define MAX_FILENAME 260

void print_banner() {
    printf("=========================================\n");
    printf("   Morphological Analyzer Launcher v2.0  \n");
    printf("=========================================\n");
}

int list_files(const char* folder, char files[][MAX_FILENAME]) {
    DIR* dir;
    struct dirent* entry;
    int count = 0;

    dir = opendir(folder);
    if (!dir) return 0;

    while ((entry = readdir(dir)) != NULL && count < MAX_FILES) {
        if (entry->d_type == DT_REG) { // 일반 파일만
            strncpy(files[count], entry->d_name, MAX_FILENAME - 1);
            files[count][MAX_FILENAME - 1] = '\0';
            count++;
        }
    }

    closedir(dir);
    return count;
}

int main() {
    char baseDir[MAX_PATH];
    char analyzeTxtDir[MAX_PATH];
    char pyScript[MAX_PATH];
    char command[1024];
    char input[260];

    // EXE 경로
    GetModuleFileNameA(NULL, baseDir, MAX_PATH);
    char* lastSlash = strrchr(baseDir, '\\');
    if (lastSlash) *lastSlash = '\0';

    snprintf(analyzeTxtDir, MAX_PATH, "%s\\analyze_txt", baseDir);
    snprintf(pyScript, MAX_PATH, "%s\\test5.py", baseDir);

    print_banner();

    while (1) {
        char files[MAX_FILES][MAX_FILENAME];
        int fileCount = list_files(analyzeTxtDir, files);

        if (fileCount == 0) {
            printf("[ERROR] No load file in analyze_txt folder\n");
            break;
        }
    	printf("\nInstructions:\n");
    	printf(" - Enter the number corresponding to the file (e.g., 1)\n");
    	printf(" - Or enter the file name (with or without extension, e.g., test.txt or test)\n");
    	printf(" - Enter 'q' to quit the launcher\n\n");
        printf("Available files in analyze_txt:\n");
        for (int i = 0; i < fileCount; i++) {
            printf(" %d) %s\n", i + 1, files[i]);
        }
        printf("> ");

        fgets(input, sizeof(input), stdin);

        // 개행 제거
        size_t len = strlen(input);
        if (len > 0 && input[len - 1] == '\n') input[len - 1] = '\0';

        // 종료
        if (strcmp(input, "q") == 0 || strcmp(input, "Q") == 0) {
            printf("[INFO] Exiting launcher.\n");
            break;
        }

        char filepath[MAX_PATH] = {0};
        int selected = 0;

        // 번호 입력인지 확인
        int choice = atoi(input);
        if (choice >= 1 && choice <= fileCount) {
            snprintf(filepath, MAX_PATH, "%s\\%s", analyzeTxtDir, files[choice - 1]);
            selected = 1;
        } else {
            // 파일 이름 입력 처리
            for (int i = 0; i < fileCount; i++) {
                if (strcmp(input, files[i]) == 0) {
                    snprintf(filepath, MAX_PATH, "%s\\%s", analyzeTxtDir, files[i]);
                    selected = 1;
                    break;
                }
                char nameOnly[MAX_FILENAME];
                strncpy(nameOnly, files[i], MAX_FILENAME);
                char* dot = strrchr(nameOnly, '.');
                if (dot) *dot = '\0';
                if (strcmp(input, nameOnly) == 0) {
                    snprintf(filepath, MAX_PATH, "%s\\%s", analyzeTxtDir, files[i]);
                    selected = 1;
                    break;
                }
            }
        }

        if (!selected) {
            printf("[ERROR] Invalid input. Please follow the instructions.\n\n");
            continue;
        }

        snprintf(command, sizeof(command), "python \"%s\" \"%s\"", pyScript, filepath);

        printf("\n[INFO] Running analysis on: %s\n", filepath);
        int result = system(command);

        if (result == 0) {
            printf("\n[INFO] Analysis complete.\n\n");
        } else {
            printf("\n[ERROR] Failed to run analysis. (code %d)\n\n", result);
        }
    }

    return 0;
}