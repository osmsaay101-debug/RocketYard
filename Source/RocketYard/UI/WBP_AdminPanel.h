#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/AdminTypes.h"
#include "WBP_AdminPanel.generated.h"

class UButton;
class UTextBlock;
class UUniformGridPanel;
class UVerticalBox;

/** Gives a button click a payload; UButton::OnClicked itself carries none */
UCLASS()
class ROCKETYARD_API UAdminPanelClick : public UObject
{
	GENERATED_BODY()

public:
	TFunction<void()> Callback;

	UFUNCTION()
	void HandleClicked();
};

/** Admin screen of every player (G-104): game mode, cheats and quick actions. Opened with F10. */
UCLASS()
class ROCKETYARD_API UWBP_AdminPanel : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	void ClosePanel();

#if WITH_EDITOR
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	static bool PopulateDesignerTemplate(UObject* WidgetBlueprintObj);
#endif

protected:
	virtual void NativeConstruct() override;
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildDefaultLayout();
	/** A saved panel may still have the old 7th cheat (hidden here) or lack Btn_Action5 (added here) */
	void AddMissingCheatButton();
	void RefreshState();
	void AddSectionTitle(UVerticalBox* Box, const TCHAR* Name, const TCHAR* Title);
	UUniformGridPanel* AddGrid(UVerticalBox* Box, const TCHAR* Name);
	UTextBlock* AddGridButton(UUniformGridPanel* Grid, int32 Column, int32 Row, const FString& Name, const FString& Label, TFunction<void()> OnClick);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAdminPanelClick>> ClickHandlers;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> ModeLabels;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> CheatLabels;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ModeHint;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_TimeFreeze;

	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Mode0;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Mode1;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Mode2;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat0;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat1;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat2;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat3;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat4;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat5;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Cheat6;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action0;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action1;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action2;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action3;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action4;
	/** G-16: "ROKETI KUR"; added at run time when the saved panel asset does not have it */
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action5;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action6;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Action7;
	UPROPERTY(meta = (BindWidgetOptional)) TObjectPtr<UButton> Btn_Close;
};
