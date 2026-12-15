#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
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

/** Host-only admin screen: game mode, cheats and quick actions. Opened with F10. */
UCLASS()
class ROCKETYARD_API UWBP_AdminPanel : public UUserWidget
{
	GENERATED_BODY()

public:
	void ClosePanel();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildDefaultLayout();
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

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_ModeHint;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_TimeFreeze;
};
